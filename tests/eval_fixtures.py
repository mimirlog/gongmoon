#!/usr/bin/env python3
"""평가용 예문(tests/fixtures/*.md)과 정답(*.key.md)으로 check.py의 탐지율과 오탐을 잰다.

  python3 tests/eval_fixtures.py [예문 폴더] [--show miss|fp] [--local]

예문은 저장소 작성자가 지어낸 글이라 저장소에 함께 둔다. 정답 파일 형식은 tests/fixtures/README.md.
- 탐지: 정답의 오류·통일·권장 표(또는 `원문` → 수정 꼴 목록)의 원문 조각마다, 스크립트 후보의
  found가 그 조각과 겹치면 잡은 것으로 센다. 문서 단위 혼용 후보(문체 혼용, 원어 괄호 혼용 등)는
  통일 항목이나 근거에 '혼용'·'통일'이 적힌 항목을 잡은 것으로 센다.
- 오탐: "건드리면 안 되는 것"의 `조각`과 겹치고 그 조각이 있는 줄에서 나온 높음·통일 후보 수.
- 기본은 references/local 없이 돈다(배포본과 같은 조건). --local이면 책 목록도 쓴다.
- 정답의 원문 조각이 예문에 없으면 정답 파일 오류로 보고 끝낸다(종료 코드 1).
"""

from __future__ import annotations

import argparse
import collections
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plugins/gongmoon/skills/gongmoon/scripts"))
from check import check  # noqa: E402

TYPES = [("보도 자료", "보도자료"), ("보도자료", "보도자료"), ("안내문", "안내문"), ("공고문", "공고문"),
         ("기안문", "기안문"), ("보고서", "보고서"), ("법령문", "법령문")]
CATS = ("오류", "통일", "권장")


@dataclass
class Item:
    cat: str  # 오류 / 통일 / 권장
    frag: str
    fix: str
    basis: str = ""


@dataclass
class Key:
    name: str
    doc_type: str
    items: list[Item] = field(default_factory=list)
    protect: list[str] = field(default_factory=list)


def norm(s: str) -> str:
    return "".join(s.split())


def pieces(frag: str) -> list[str]:
    return [p.strip() for p in frag.split("…") if norm(p)]


def parse_key(path: Path) -> Key:
    text = path.read_text(encoding="utf-8")
    head = text.splitlines()[0] if text else ""
    doc_type = next((v for k, v in TYPES if k in head), "기타")
    key = Key(path.name.replace(".key.md", ""), doc_type)
    sect = None
    for line in text.splitlines():
        if line.startswith("## "):
            h = line[3:]
            sect = "보호" if "건드리" in h else next((c for c in CATS if c in h), None)
            continue
        if sect is None:
            continue
        if sect == "보호":
            key.protect += re.findall(r"`([^`]+)`", line)
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 2 or cells[0] in ("원문", "") or set(cells[0]) <= set("-: "):
                continue
            frag, fix = cells[0].strip("`"), cells[1]
            if "고치지 않음" in fix:
                key.protect.append(frag)  # 함정: 맞는 것
            else:
                key.items.append(Item(sect, frag, fix, cells[2] if len(cells) > 2 else ""))
        else:  # 옛 정답 꼴: - `원문` → `수정`
            for a, b in re.findall(r"`([^`]+)`\s*→\s*`?([^`,(]+)", line):
                key.items.append(Item(sect, a, b.strip()))
    return key


def overlaps(frag: str, found: str, strict: bool = False) -> bool:
    f, g = norm(frag), norm(found)
    if not f or not g:
        return False
    if strict and len(g) < 2:
        return False
    return g in f or f in g


def evaluate(folder: Path, use_local: bool = False, show: str | None = None, out=sys.stdout):
    """예문마다 [이름, 종류, {구분: [고칠 곳, 잡음]}, 오탐]을 돌려준다."""
    rows, bad = [], []
    for kp in sorted(folder.glob("*.key.md")):
        key = parse_key(kp)
        src = kp.with_name(key.name + ".md")
        if not src.exists():
            continue
        text = src.read_text(encoding="utf-8")
        flat = norm(text)
        for frag in [p for it in key.items for p in pieces(it.frag)] + [p for x in key.protect for p in pieces(x)]:
            if norm(frag) not in flat:
                bad.append(f"{kp.name}: 예문에 없는 조각 '{frag}'")
        found = check(text, key.doc_type, use_local)
        score = {c: [0, 0] for c in CATS}
        for it in key.items:
            score[it.cat][0] += 1
            ok = any(overlaps(p, x.found) for p in pieces(it.frag) for x in found)
            if not ok and (it.cat == "통일" or "혼용" in it.basis or "통일" in it.basis):
                ok = any(x.level == "통일" and "혼용" in x.kind for x in found)
            if ok:
                score[it.cat][1] += 1
            elif show == "miss":
                print(f"MISS {key.name} [{it.cat}] {it.frag} → {it.fix}", file=out)
        lines = [norm(l) for l in text.splitlines()]

        def on_line(p, x):  # 보호 조각이 그 후보가 나온 줄에 있어야 오탐으로 센다
            return x.line == 0 or (0 < x.line <= len(lines) and norm(p) in lines[x.line - 1])

        fp = [x for x in found if x.level in ("높음", "통일")
              and any(overlaps(p, x.found, strict=True) and on_line(p, x) for pr in key.protect for p in pieces(pr))]
        if show == "fp":
            for x in fp:
                print(f"FP   {key.name} [{x.level}] {x.kind}: {x.found} → {x.suggest}", file=out)
        rows.append((key.name, key.doc_type, score, len(fp)))
    return rows, bad


def fmt(score) -> str:
    return "  ".join(f"{c} {h:2}/{n:2}" + (f" ({h / n:4.0%})" if n else "       ") for c, (n, h) in score.items())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", type=Path, default=HERE / "fixtures")
    ap.add_argument("--show", choices=["miss", "fp"])
    ap.add_argument("--local", action="store_true", help="references/local의 책 목록도 씀")
    a = ap.parse_args()
    rows, bad = evaluate(a.folder, a.local, a.show)
    if bad:
        print("\n".join(bad))
        sys.exit(1)
    by_type = collections.defaultdict(lambda: ({c: [0, 0] for c in CATS}, [0]))
    print(f"{'예문':10} {'종류':6} 탐지(오류·통일·권장)                          오탐")
    for name, dt, score, fp in rows:
        print(f"{name:10} {dt:6} {fmt(score)}  {fp}")
        for t in (dt, "전체"):
            s, f = by_type[t]
            for c in CATS:
                s[c][0] += score[c][0]
                s[c][1] += score[c][1]
            f[0] += fp
    print()
    for t, (s, f) in sorted(by_type.items(), key=lambda kv: kv[0] == "전체"):
        print(f"{t:17} {fmt(s)}  {f[0]}")


if __name__ == "__main__":
    main()
