#!/usr/bin/env python3
"""워드(.docx) 원본에 교정 내용을 '변경 내용 추적'으로 넣은 사본을 만든다(표준 라이브러리만 씀).

사용법
  python3 apply_docx.py 원본.docx 수정.json -o 원본_교정.docx

수정.json 형식(수정 내역 표를 그대로 옮긴다)
  [{"find": "2026.12.1", "replace": "2026. 12. 1."},
   {"find": "금번", "replace": "이번", "all": true}]

- find는 한 문단 안의 글이어야 한다(문단을 넘는 글은 찾지 못한다). 글자 모양이 달라지는 곳에 걸쳐 있어도 된다.
- 기본으로 첫 번째 것만 바꾼다. "all": true면 모두 바꾼다.
- 원본은 그대로 두고 새 파일을 만든다. 워드에서 열면 바뀐 곳이 빨간 줄로 보이고 하나씩 수락·거부할 수 있다.
- 찾지 못한 항목은 끝에 알려 준다.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"
AUTHOR = "gongmoon"


def q(tag: str) -> str:
    return f"{{{W}}}{tag}"


def run_text(r) -> str | None:
    """글자만 든 run의 글. 탭·그림 같은 것이 있으면 None(그 run은 건너뛴다)."""
    parts = []
    for c in r:
        if c.tag == q("rPr"):
            continue
        if c.tag == q("t"):
            parts.append(c.text or "")
        else:
            return None
    return "".join(parts)


def make_run(rpr, text: str, deleted: bool = False):
    r = ET.Element(q("r"))
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = ET.SubElement(r, q("delText" if deleted else "t"))
    t.text = text
    t.set(f"{{{XML_NS}}}space", "preserve")
    return r


class Editor:
    def __init__(self):
        self.next_id = 9000
        self.date = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def mark(self, tag: str):
        el = ET.Element(q(tag))
        el.set(q("id"), str(self.next_id))
        el.set(q("author"), AUTHOR)
        el.set(q("date"), self.date)
        self.next_id += 1
        return el

    def apply(self, p, find: str, replace: str, once: bool) -> int:
        done = 0
        while True:
            runs = [(r, run_text(r)) for r in list(p) if r.tag == q("r")]
            runs = [(r, t) for r, t in runs if t is not None]
            # 글이 이어지는 run끼리 묶어 찾는다
            full, spans, pos = "", [], 0
            for r, t in runs:
                spans.append((r, pos, pos + len(t), t))
                full += t
                pos += len(t)
            idx = full.find(find)
            if idx < 0 or not find:
                return done
            end = idx + len(find)
            hit = [(r, a, b, t) for r, a, b, t in spans if b > idx and a < end]
            children = list(p)
            if any(children.index(hit[k + 1][0]) != children.index(hit[k][0]) + 1 for k in range(len(hit) - 1)):
                return done  # 중간에 다른 요소가 끼어 있으면 건드리지 않는다
            first_rpr = hit[0][0].find(q("rPr"))
            at = children.index(hit[0][0])
            new_nodes = []
            for r, a, b, t in hit:
                rpr = r.find(q("rPr"))
                lo, hi = max(idx, a) - a, min(end, b) - a
                if lo > 0:
                    new_nodes.append(make_run(rpr, t[:lo]))
                d = self.mark("del")
                d.append(make_run(rpr, t[lo:hi], deleted=True))
                new_nodes.append(d)
                if r is hit[-1][0]:
                    if replace:
                        ins = self.mark("ins")
                        ins.append(make_run(first_rpr, replace))
                        new_nodes.append(ins)
                    if hi < len(t):
                        new_nodes.append(make_run(rpr, t[hi:]))
                p.remove(r)
            for k, node in enumerate(new_nodes):
                p.insert(at + k, node)
            done += 1
            if once:
                return done


def register_namespaces(xml: str) -> None:
    for prefix, uri in re.findall(r'xmlns:([A-Za-z0-9]+)="([^"]+)"', xml):
        ET.register_namespace(prefix, uri)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("docx", type=Path)
    parser.add_argument("edits", type=Path, help="수정 목록 JSON")
    parser.add_argument("-o", "--output", type=Path, help="결과 파일(기본: 원본이름_교정.docx)")
    args = parser.parse_args()
    edits = json.loads(args.edits.read_text(encoding="utf-8"))
    out = args.output or args.docx.with_name(args.docx.stem + "_교정.docx")
    if out.resolve() == args.docx.resolve():
        sys.exit("원본을 덮어쓰지 않습니다. 다른 파일 이름을 주세요.")

    with zipfile.ZipFile(args.docx) as z:
        xml = z.read("word/document.xml").decode("utf-8")
        items = [(i, z.read(i.filename)) for i in z.infolist()]
    register_namespaces(xml)
    root = ET.fromstring(xml)
    ed = Editor()
    paras = [p for p in root.iter(q("p"))]
    missing = []
    for e in edits:
        n = 0
        for p in paras:
            n += ed.apply(p, e["find"], e.get("replace", ""), once=not e.get("all") and n == 0)
            if n and not e.get("all"):
                break
        if not n:
            missing.append(e["find"])

    body = ET.tostring(root, encoding="unicode")
    # ElementTree가 쓰지 않는 네임스페이스 선언을 지우므로 원래 머리 태그를 되살린다(mc:Ignorable 보존)
    orig_head = re.match(r"\s*(<\?xml[^>]*\?>)?\s*(<w:document\b[^>]*>)", xml)
    new_head = re.match(r"<[^>]*document\b[^>]*>", body)
    if orig_head and new_head:
        body = orig_head.group(2) + body[new_head.end():]
        body = re.sub(r"</[A-Za-z0-9]+:document>\s*$", "</w:document>", body)
    body = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + body

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for info, data in items:
            z.writestr(info, body.encode("utf-8") if info.filename == "word/document.xml" else data)
    print(f"{out} (바꾼 항목 {len(edits) - len(missing)}/{len(edits)})")
    if missing:
        print("찾지 못한 항목(문단을 넘거나 원문과 다름):")
        for m in missing:
            print(f"  - {m}")


if __name__ == "__main__":
    main()
