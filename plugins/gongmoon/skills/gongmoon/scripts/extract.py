#!/usr/bin/env python3
"""한글(.hwp, .hwpx)·워드(.docx)·PDF 문서에서 교정할 글을 뽑는다(파이썬 표준 라이브러리만 씀).

사용법
  python3 extract.py 문서.hwp            # 표준 출력으로
  python3 extract.py 문서.docx -o 문서.md # 파일로

- 문단마다 한 줄로 쓴다. 표의 칸은 문단 단위로 차례대로 나온다.
- .hwp는 한글 97 이후 형식(HWP 5.x)을 읽는다. 암호를 건 문서와 배포용 문서는 읽지 못한다.
  이때는 한글에서 .hwpx나 .docx로 저장해 다시 시도한다.
- .pdf는 pdftotext(poppler)가 있어야 한다.
"""

from __future__ import annotations

import argparse
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree as ET


# ---------------------------------------------------------------------------
# 복합 문서 파일(CFB/OLE) 읽기: .hwp가 이 형식이다


class Cfb:
    def __init__(self, data: bytes):
        if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("복합 문서(OLE) 형식이 아닙니다")
        self.d = data
        self.ss = 1 << struct.unpack_from("<H", data, 30)[0]
        self.mss = 1 << struct.unpack_from("<H", data, 32)[0]
        n_fat, first_dir, _, self.cutoff, first_mini, n_mini, first_difat, n_difat = \
            struct.unpack_from("<IIIIIIII", data, 44)
        fat_secs = [x for x in struct.unpack_from("<109I", data, 76) if x < 0xFFFFFFFA]
        sec = first_difat
        for _ in range(n_difat):
            if sec >= 0xFFFFFFFA:
                break
            vals = struct.unpack_from(f"<{self.ss // 4}I", self._sec(sec))
            fat_secs += [x for x in vals[:-1] if x < 0xFFFFFFFA]
            sec = vals[-1]
        fat = b"".join(self._sec(s) for s in fat_secs[:n_fat])
        self.fat = struct.unpack(f"<{len(fat) // 4}I", fat)
        dirs = self._chain(first_dir)
        self.entries = []
        for off in range(0, len(dirs), 128):
            e = dirs[off:off + 128]
            name_len = struct.unpack_from("<H", e, 64)[0]
            name = e[:max(0, name_len - 2)].decode("utf-16-le", "ignore")
            kind = e[66]
            left, right, child = struct.unpack_from("<III", e, 68)
            start, size = struct.unpack_from("<IQ", e, 116)
            self.entries.append({"name": name, "kind": kind, "left": left, "right": right,
                                 "child": child, "start": start, "size": size & 0xFFFFFFFF})
        root = self.entries[0]
        self.ministream = self._chain(root["start"])[:root["size"]] if root["start"] < 0xFFFFFFFA else b""
        mf = self._chain(first_mini) if n_mini else b""
        self.minifat = struct.unpack(f"<{len(mf) // 4}I", mf) if mf else ()

    def _sec(self, n: int) -> bytes:
        off = (n + 1) * self.ss
        return self.d[off:off + self.ss]

    def _chain(self, start: int) -> bytes:
        out, seen, sec = [], set(), start
        while sec < 0xFFFFFFFA and sec not in seen and sec < len(self.fat):
            seen.add(sec)
            out.append(self._sec(sec))
            sec = self.fat[sec]
        return b"".join(out)

    def _mini(self, start: int, size: int) -> bytes:
        out, seen, sec = [], set(), start
        while sec < 0xFFFFFFFA and sec not in seen and sec < len(self.minifat):
            seen.add(sec)
            out.append(self.ministream[sec * self.mss:(sec + 1) * self.mss])
            sec = self.minifat[sec]
        return b"".join(out)[:size]

    def _children(self, idx: int) -> list[int]:
        """디렉터리 항목 idx의 자식들(레드-블랙 트리)을 모은다."""
        out, stack = [], [self.entries[idx]["child"]]
        while stack:
            n = stack.pop()
            if n >= len(self.entries):
                continue
            out.append(n)
            stack += [self.entries[n]["left"], self.entries[n]["right"]]
        return out

    def find(self, path: str) -> bytes | None:
        idx = 0
        for part in path.split("/"):
            idx = next((c for c in self._children(idx) if self.entries[c]["name"] == part), -1)
            if idx < 0:
                return None
        e = self.entries[idx]
        if e["size"] < self.cutoff:
            return self._mini(e["start"], e["size"])
        return self._chain(e["start"])[:e["size"]]

    def names(self, path: str) -> list[str]:
        idx = 0
        for part in path.split("/"):
            idx = next((c for c in self._children(idx) if self.entries[c]["name"] == part), -1)
            if idx < 0:
                return []
        return [self.entries[c]["name"] for c in self._children(idx)]


# ---------------------------------------------------------------------------
# HWP 5.x 본문

HWPTAG_PARA_TEXT = 67
SINGLE = {0, 10, 13} | set(range(24, 32))  # 한 글자(2바이트)짜리 제어 문자


def para_text(raw: bytes) -> str:
    out, i, n = [], 0, len(raw) // 2
    while i < n:
        ch = struct.unpack_from("<H", raw, i * 2)[0]
        if ch >= 32:
            out.append(chr(ch))
            i += 1
        elif ch in SINGLE:
            if ch == 10:
                out.append("\n")
            i += 1
        else:
            if ch == 9:
                out.append("\t")
            i += 8  # 확장·인라인 제어 문자는 8글자(16바이트)를 차지한다
    return "".join(out)


def read_hwp(path: Path) -> str:
    cfb = Cfb(path.read_bytes())
    header = cfb.find("FileHeader")
    if not header or not header.startswith(b"HWP Document File"):
        raise ValueError("HWP 5.x 문서가 아닙니다(한글 97 이전 형식은 한글에서 다시 저장하세요)")
    flags = struct.unpack_from("<I", header, 36)[0]
    if flags & 0x2:
        raise ValueError("암호가 걸린 문서입니다")
    if flags & 0x4:
        raise ValueError("배포용 문서라 본문을 읽을 수 없습니다. 한글에서 다른 형식으로 저장하세요")
    compressed = bool(flags & 0x1)
    sections = sorted((n for n in cfb.names("BodyText") if n.startswith("Section")), key=lambda s: int(s[7:] or 0))
    paras = []
    for name in sections:
        data = cfb.find(f"BodyText/{name}") or b""
        if compressed:
            data = zlib.decompress(data, -15)
        pos = 0
        while pos + 4 <= len(data):
            h = struct.unpack_from("<I", data, pos)[0]
            tag, size = h & 0x3FF, h >> 20
            pos += 4
            if size == 0xFFF:
                size = struct.unpack_from("<I", data, pos)[0]
                pos += 4
            if tag == HWPTAG_PARA_TEXT:
                paras.append(para_text(data[pos:pos + size]))
            pos += size
    return "\n".join(p.rstrip() for p in paras)


# ---------------------------------------------------------------------------
# HWPX, DOCX (압축된 XML)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_hwpx(path: Path) -> str:
    paras = []
    with zipfile.ZipFile(path) as z:
        names = sorted((n for n in z.namelist() if re.match(r"Contents/section\d+\.xml$", n)),
                       key=lambda n: int(re.search(r"(\d+)", n).group(1)))
        for name in names:
            root = ET.fromstring(z.read(name))
            for p in root.iter():
                if local(p.tag) != "p":
                    continue
                text = []
                for run in p:
                    if local(run.tag) != "run":
                        continue
                    for t in run:
                        if local(t.tag) == "t":
                            text.append("".join(t.itertext()))
                        elif local(t.tag) == "tab":
                            text.append("\t")
                paras.append("".join(text))
    return "\n".join(p.rstrip() for p in paras)


def docx_runs_text(p) -> str:
    out = []
    for el in p.iter():
        name = local(el.tag)
        if name == "t" and el.text:
            out.append(el.text)
        elif name == "tab":
            out.append("\t")
        elif name in ("br", "cr"):
            out.append("\n")
    return "".join(out)


def read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    paras = []
    for p in root.iter():
        if local(p.tag) != "p":
            continue
        # 지운 글(w:del)은 빼고, 표 안 문단은 그 문단에서 따로 센다
        for d in [e for e in p.iter() if local(e.tag) == "del"]:
            d.clear()
        own = [c for c in p if local(c.tag) in ("r", "hyperlink", "ins", "smartTag", "fldSimple")]
        paras.append("".join(docx_runs_text(c) for c in own))
    return "\n".join(p.rstrip() for p in paras)


def read_pdf(path: Path) -> str:
    if not shutil.which("pdftotext"):
        raise ValueError("PDF를 읽으려면 pdftotext(poppler)가 필요합니다")
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True, capture_output=True, text=True).stdout


def extract(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".hwp":
        return read_hwp(path)
    if ext == ".hwpx":
        return read_hwpx(path)
    if ext == ".docx":
        return read_docx(path)
    if ext == ".pdf":
        return read_pdf(path)
    return path.read_text(encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("path", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="결과를 쓸 파일(없으면 표준 출력)")
    args = parser.parse_args()
    try:
        text = extract(args.path)
    except (ValueError, zipfile.BadZipFile, KeyError, zlib.error, struct.error) as e:
        sys.exit(f"읽을 수 없습니다: {e}")
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(f"{args.output} ({len(text.splitlines())}줄)")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
