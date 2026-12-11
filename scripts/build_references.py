#!/usr/bin/env python3
"""공공언어 책 PDF에서 스킬용 참고 자료(references/local/)를 만든다.

두 책은 저작권 문제로 저장소에 넣지 않았다. 각 기관 누리집에서 PDF를 직접
내려받은 뒤 이 스크립트로 각자 만들어 쓴다.

필요한 PDF(하나만 있어도 된다. 주 기준은 국립국어원 자료)
  1. 국립국어원, 『한눈에 알아보는 공공언어 바로 쓰기』 개정판(2022)            --nikl
  2. 국립국어원, 『공공언어 감수 전문가 양성을 위한 지침서』(주교재, 2020)       --guide
  3. 국립국어원, 『행정문서 표현 개선 및 쉬운 공공언어 쓰기 지침 개발』(2021)   --report
     (국립국어원 연구 보고서. 보조 자료)
  4. (선택) 감사원, 『품격 있는 공공언어 길잡이』(2019)                          --bai

필요한 프로그램
  - poppler(pdftotext, pdftoppm):  macOS `brew install poppler`, Ubuntu `apt install poppler-utils`
  - 2·4번은 글자가 그림으로 되어 있어 OCR이 필요하다:
    tesseract와 한국어 데이터  macOS `brew install tesseract tesseract-lang`,
                               Ubuntu `apt install tesseract-ocr tesseract-ocr-kor`

사용법
  python scripts/build_references.py --nikl <1번 PDF> --guide <2번 PDF> --report <3번 PDF>

만드는 파일(스킬 폴더의 references/local/)
  nikl-text.md     1번 책 본문(쪽 표시 [p.N] 포함)
  terms-nikl.tsv   1번 책의 찾아보기, 필수 개선 행정용어, 일본어 투 용어 목록
  guide-text.md    2번 책 본문(OCR, 쪽 표시 포함)
  terms-guide.tsv  2번 책 부록 "자주 쓰이는 주요 용어 개선 목록"(OCR)
  report-text.md   3번 보고서 본문(쪽 표시 포함)
  bai-text.md      4번 책 본문(OCR)
  terms-bai.tsv    4번 책의 외래어 표기 용례와 정비(순화) 대상 용어(OCR)

TSV 열: 대상 / 다듬은 말·바른 표기 / 종류(순화·표기·띄어쓰기·맞춤법·표현) / 출처
OCR 결과에는 잘못 읽은 글자가 섞일 수 있다. 스킬은 이 목록을 "후보"로만 쓴다.

기본값으로는 저장소 안의 스킬 폴더에 만든다. 이 폴더는 .gitignore에 들어 있다.
이미 설치한 스킬 폴더에 바로 넣으려면 --skill-dir로 그 폴더를 지정한다.
  예: --skill-dir ~/.claude/skills/gongmoon (Claude Code)
      --skill-dir ~/.codex/skills/gongmoon (Codex)
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SKILL_DIR = ROOT / "plugins/gongmoon/skills/gongmoon"

# 1번 책: PDF 쪽 = 책 쪽 + 1
NIKL_OFFSET = 1
NIKL_INDEX = range(121, 141)      # 찾아보기(책 120~139쪽)
NIKL_LISTS = range(146, 151)      # 필수 개선 행정용어 100개, 일본어 투 50개(책 145~149쪽)
# 감수 지침서: PDF 쪽 = 책 쪽 + 1
GUIDE_OFFSET = 1
GUIDE_TERMS = range(215, 229)     # 부록 자주 쓰이는 주요 용어 개선 목록(책 214~227쪽)
# 감사원 책: PDF 쪽 = 책 쪽
BAI_LOANWORDS = range(102, 112)   # 부록 2 외래어 표기 용례
BAI_TERMS = range(112, 122)       # 부록 3 정비(순화) 대상 용어

HEADER_WORDS = {"외래어/외국어", "다듬은 말", "한자어", "일본어 투 용어", "권장 표현", "부록", "대상어", "다듬은말"}


def need(tool: str, hint: str) -> None:
    if not shutil.which(tool):
        sys.exit(f"{tool}이(가) 필요합니다: {hint}")


def run(args: list[str]) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def page_count(pdf: Path) -> int:
    m = re.search(r"Pages:\s+(\d+)", run(["pdfinfo", str(pdf)]))
    return int(m.group(1)) if m else 0


# ---------------------------------------------------------------------------
# 1번 책(국립국어원): 글자 추출이 되는 PDF


def nikl_text(pdf: Path) -> str:
    out = []
    for n in range(1, page_count(pdf) + 1):
        body = run(["pdftotext", "-f", str(n), "-l", str(n), "-layout", str(pdf), "-"])
        body = "\n".join(l.rstrip() for l in body.splitlines() if l.strip())
        out.append(f"\n[p.{n - NIKL_OFFSET}]\n{body}")
    return "# 『한눈에 알아보는 공공언어 바로 쓰기』(국립국어원, 2022) 본문\n\n" \
           "사용자가 내려받은 PDF에서 만든 개인용 참고 자료. 배포하지 말 것. [p.N]은 책 쪽수.\n" + "\n".join(out) + "\n"


def nikl_index(pdf: Path) -> list[tuple[str, str, str, str]]:
    """찾아보기: '틀린 것  바른 것  쪽' 줄을 읽는다."""
    rows, kind = [], ""
    kinds = {"맞춤법": "맞춤법", "띄어쓰기": "띄어쓰기", "낱말": "순화", "표현": "표현"}
    for n in NIKL_INDEX:
        for line in run(["pdftotext", "-f", str(n), "-l", str(n), "-layout", str(pdf), "-"]).splitlines():
            head = re.sub(r"\(.*?\)", "", line).strip()
            if head in kinds:
                kind = kinds[head]
                continue
            m = re.match(r"^\s*(.+?)\s{2,}(.+?)\s{2,}(\d{1,3}(?:,\s*\d{1,3})*)\s*$", line)
            if not m or not kind:
                continue
            wrong, right, pages = m.groups()
            if kind == "맞춤법":  # 첫 열은 규칙 이름
                parts = re.split(r"\s{2,}", right)
                if len(parts) >= 2:
                    wrong, right = parts[0], " ".join(parts[1:])
                else:
                    continue
            right = re.sub(r"\s{2,}", " / ", right.strip())
            rows.append((wrong.strip(), right, "표기" if kind == "순화" and is_spelling_fix(wrong, right) else kind,
                         f"공공언어 바로 쓰기 p.{pages.replace(' ', '')}"))
    return rows


def is_spelling_fix(wrong: str, right: str) -> bool:
    """'메뉴얼 → 매뉴얼'처럼 같은 첫소리의 모음·받침만 다른 외래어 표기 고침인지 판단."""
    first = right.split("/")[0].split(",")[0].strip()
    if len(wrong) != len(first) or wrong == first or "내역" in wrong:
        return False
    tense = {"ㄲ": "ㄱ", "ㄸ": "ㄷ", "ㅃ": "ㅂ", "ㅆ": "ㅅ", "ㅉ": "ㅈ"}

    def cho(ch):
        code = ord(ch) - 0xAC00
        if not 0 <= code < 11172:
            return ch
        c = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"[code // 588]
        return tense.get(c, c)

    diffs = [(a, b) for a, b in zip(wrong, first) if a != b]
    return len(diffs) <= 2 and all(cho(a) == cho(b) for a, b in diffs)


def bbox_lines(pdf: Path, page: int) -> list[tuple[float, float, str]]:
    raw = run(["pdftotext", "-f", str(page), "-l", str(page), "-bbox-layout", str(pdf), "-"])
    out = []
    for m in re.finditer(r'<line xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>(.*?)</line>', raw, re.S):
        words = re.findall(r">([^<]+)</word>", m.group(3))
        text = html.unescape(" ".join(words)).strip()
        if text:
            out.append((float(m.group(1)), float(m.group(2)), text))
    return out


def two_pair_table(lines: list[tuple[float, float, str]]) -> list[tuple[str, str]]:
    """'대상 | 다듬은 말 | 대상 | 다듬은 말' 표를 읽는다. 칸 안 줄바꿈을 합친다."""
    lines = [l for l in lines if l[2] not in HEADER_WORDS and not l[2].startswith("*") and not re.fullmatch(r"\d{1,3}", l[2])]
    xs = sorted(round(x / 6) * 6 for x, _, _ in lines)
    clusters: list[list[float]] = []
    for x in xs:
        if clusters and x - clusters[-1][-1] <= 10:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    cols = sorted(sorted(clusters, key=len, reverse=True)[:4], key=lambda c: c[0])
    if len(cols) < 4:
        return []
    starts = [c[0] for c in cols]

    def col(x):
        return min(range(4), key=lambda k: abs(x - starts[k]))

    pairs = []
    for t, v in ((0, 1), (2, 3)):
        terms = sorted((y, s) for x, y, s in lines if col(x) == t)
        vals = sorted((y, s) for x, y, s in lines if col(x) == v)
        groups: list[list[tuple[float, str]]] = []
        for y, s in terms:
            if groups and y - groups[-1][-1][0] <= 13:
                groups[-1].append((y, s))
            else:
                groups.append([(y, s)])
        if not groups:
            continue
        centers = [(g[0][0] + g[-1][0]) / 2 for g in groups]
        buckets: list[list[str]] = [[] for _ in groups]
        for y, s in vals:
            buckets[min(range(len(groups)), key=lambda k: abs(centers[k] - y))].append(s)
        for g, b in zip(groups, buckets):
            term = " ".join(s for _, s in g)
            if re.search(r"[가-힣A-Za-z]", term):
                pairs.append((term, " ".join(b)))
    return pairs


def nikl_lists(pdf: Path) -> list[tuple[str, str, str, str]]:
    rows = []
    for n in NIKL_LISTS:
        for term, right in two_pair_table(bbox_lines(pdf, n)):
            for t in re.split(r"\s+/\s+|\s+/$", term):  # '계류 / 계류되다 / 계류 중' 같은 묶음
                t = re.sub(r"\(.*?\)", "", t).strip()
                if t:
                    rows.append((t, right, "순화", f"공공언어 바로 쓰기 p.{n - NIKL_OFFSET}"))
    return rows


# ---------------------------------------------------------------------------
# 2번 책(감사원): 그림으로 된 PDF → OCR


def ocr_page(pdf: Path, page: int, tmp: Path, lang: str = "kor") -> str:
    base = tmp / f"p{page}"
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "200", "-gray", "-png", "-singlefile",
                    str(pdf), str(base)], check=True, capture_output=True)
    return run(["tesseract", f"{base}.png", "-", "-l", lang, "--psm", "6"])


def columns(line: str) -> list[str]:
    return [c.strip(" |ㅣ;:=") for c in re.split(r"\s{3,}", line.strip()) if c.strip(" |ㅣ;:=")]


def bai_tables(pdf: Path, tmp: Path) -> list[tuple[str, str, str, str]]:
    rows = []
    for n in BAI_LOANWORDS:
        for line in ocr_page(pdf, n, tmp, "kor+eng").splitlines():
            c = columns(line)
            if len(c) >= 3 and re.fullmatch(r"[가-힣 /]{2,}", c[0]) and re.fullmatch(r"[가-힣 /]{2,}", c[2]):
                for wrong in c[2].split("/"):
                    rows.append((wrong.strip(), c[0].strip(), "표기", f"공공언어 길잡이 p.{n}(OCR)"))
    for n in BAI_TERMS:
        for line in ocr_page(pdf, n, tmp).splitlines():
            c = columns(line)
            if len(c) >= 2 and re.fullmatch(r"[가-힣 ,/()]{2,}", c[0]):
                for t in re.split(r"[,/]", c[0]):
                    t = re.sub(r"\(.*?\)", "", t).strip()
                    if len(t) >= 2:
                        rows.append((t, c[-1], "순화", f"공공언어 길잡이 p.{n}(OCR)"))
    return rows


def bai_text(pdf: Path, tmp: Path) -> str:
    out = []
    total = page_count(pdf)
    for n in range(1, total + 1):
        print(f"\r  OCR {n}/{total}", end="", file=sys.stderr, flush=True)
        body = "\n".join(l.rstrip() for l in ocr_page(pdf, n, tmp).splitlines() if l.strip())
        out.append(f"\n[p.{n}]\n{body}")
    print(file=sys.stderr)
    return "# 『품격 있는 공공언어 길잡이』(감사원, 2019) 본문(OCR)\n\n" \
           "사용자가 내려받은 PDF를 OCR로 읽은 개인용 참고 자료. 배포하지 말 것. 잘못 읽은 글자가 있을 수 있다. [p.N]은 책 쪽수.\n" \
           + "\n".join(out) + "\n"

# ---------------------------------------------------------------------------
# 감수 지침서(국립국어원, 2020): 글자가 그림인 PDF


def ocr_text(pdf: Path, tmp: Path, title: str, offset: int) -> str:
    out = []
    total = page_count(pdf)
    for n in range(1, total + 1):
        print(f"\r  OCR {n}/{total}", end="", file=sys.stderr, flush=True)
        body = "\n".join(l.rstrip() for l in ocr_page(pdf, n, tmp).splitlines() if l.strip())
        out.append(f"\n[p.{n - offset}]\n{body}")
    print(file=sys.stderr)
    return f"# {title} 본문(OCR)\n\n" \
           "사용자가 내려받은 PDF를 OCR로 읽은 개인용 참고 자료. 배포하지 말 것. 잘못 읽은 글자가 있을 수 있다. [p.N]은 책 쪽수.\n" \
           + "\n".join(out) + "\n"


def gray_page(pdf: Path, page: int, tmp: Path, dpi: int) -> tuple[int, int, bytes]:
    base = tmp / f"g{page}"
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-gray", "-singlefile",
                    str(pdf), str(base)], check=True, capture_output=True)
    data = Path(f"{base}.pgm").read_bytes()
    head = data.split(maxsplit=4)
    w, h = int(head[1]), int(head[2])
    return w, h, data[-w * h:]


def table_rules(w: int, h: int, px: bytes) -> list[tuple[int, int, int, int]]:
    """표의 가로줄(쪽 너비의 절반 넘게 이어진 어두운 줄)을 찾는다. (위 y, 아래 y, 왼쪽 x, 오른쪽 x)"""
    found = []
    for y in range(h):
        row = px[y * w:(y + 1) * w]
        best = cur = start = best_start = 0
        for x in range(0, w, 2):
            if row[x] < 235:
                if cur == 0:
                    start = x
                cur += 2
                if cur > best:
                    best, best_start = cur, start
            else:
                cur = 0
        if best > w * 0.5:
            if found and y - found[-1][1] <= 3:
                found[-1] = (found[-1][0], y, found[-1][2], found[-1][3])
            else:
                found.append((y, y, best_start, best_start + best))
    return found


def ocr_words(pdf: Path, page: int, box: tuple[int, int, int, int], tmp: Path, dpi: int) -> list[dict]:
    x, y, w, h = box
    base = tmp / f"c{page}"
    subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", str(dpi), "-gray", "-png", "-singlefile",
                    "-x", str(x), "-y", str(y), "-W", str(w), "-H", str(h), str(pdf), str(base)],
                   check=True, capture_output=True)
    tsv = run(["tesseract", f"{base}.png", "-", "-l", "kor+eng", "--psm", "4", "tsv"])
    words = []
    for line in tsv.splitlines()[1:]:
        c = line.split("\t")
        if len(c) == 12 and c[0] == "5" and c[11].strip():
            words.append({"y": y + int(c[7]) + int(c[9]) / 2, "l": int(c[6]), "r": int(c[6]) + int(c[8]),
                          "h": int(c[9]), "t": c[11].strip(), "ln": (int(c[2]), int(c[3]), int(c[4]))})
    return words


def join_words(words: list[dict]) -> str:
    """OCR 낱말을 줄 순서대로 잇는다. 글자 사이가 좁으면 붙인다(OCR이 음절 사이를 띄우는 문제)."""
    words = sorted(words, key=lambda w: (w["ln"], w["l"]))
    text, prev = "", None
    for w in words:
        if prev is None:
            text = w["t"]
        elif w["ln"] != prev["ln"]:
            text += " " + w["t"]
        else:
            gap = w["l"] - prev["r"]
            text += ("" if gap < 0.28 * max(w["h"], prev["h"]) else " ") + w["t"]
        prev = w
    return text


def ocr_noisy(text: str) -> bool:
    tokens = text.split()
    if not tokens or not re.search(r"[가-힣]{2}", text) or re.search(r"[ㄱ-ㅣ]|[A-Z]{2,}[a-z]?[가-힣]|\d\|", text):
        return True
    bad = [t for t in tokens if re.fullmatch(r"[A-Za-z@=;:'\"|.,-]+|[가-힣]", t.strip(",()"))]
    return len(bad) > max(1, len(tokens) // 5)


PREFIX = {"제", "각", "총", "동", "본", "당", "귀", "전", "현", "타", "약", "및", "등", "수", "새", "그", "이", "첫", "온", "옛"}


def fix_spacing(text: str) -> str:
    """'카 셰 어링'처럼 OCR이 음절 사이를 띄운 곳을 붙인다(관형사·접두사처럼 쓰이는 한 글자는 그대로)."""
    tokens = text.split(" ")
    out: list[str] = []
    for t in tokens:
        if out and re.fullmatch(r"[가-힣]+", t) and re.fullmatch(r"[가-힣]+", out[-1]) and \
                ((len(t) == 1 and out[-1] not in PREFIX) or (len(out[-1]) == 1 and out[-1] not in PREFIX)):
            out[-1] += t
        else:
            out.append(t)
    return " ".join(out)


def clean_right(text: str) -> str:
    text = re.sub(r"\(\d\)|[①-⑩@]|^\(", ", ", text)
    text = re.sub(r"\s*,\s*(,\s*)+", ", ", text)
    return text.strip(" ,|")


def guide_terms(pdf: Path, tmp: Path, dpi: int = 300) -> list[tuple[str, str, str, str]]:
    rows = []
    for n in GUIDE_TERMS:
        w, h, px = gray_page(pdf, n, tmp, dpi)
        rules = table_rules(w, h, px)
        if len(rules) < 3:
            continue
        left, right = min(r[2] for r in rules), max(r[3] for r in rules)
        width, top, bottom = right - left, rules[0][1], rules[-1][0]
        # 열: 번호 | 순화 및 표준화 대상어 | 원어 | 순화어 및 표준화 용어
        c1, c2, c3 = left + int(width * 0.085), left + int(width * 0.34), left + int(width * 0.555)
        targets = ocr_words(pdf, n, (c1, top, c2 - c1, bottom - top), tmp, dpi)
        answers = ocr_words(pdf, n, (c3, top, right - c3, bottom - top), tmp, dpi)
        src = f"감수 지침서 p.{n - GUIDE_OFFSET}(OCR)"
        for i in range(len(rules) - 1):
            a, b = rules[i][1], rules[i + 1][0]
            if b - a < 40:
                continue
            tg = join_words([x for x in targets if a < x["y"] < b])
            rt = clean_right(join_words([x for x in answers if a < x["y"] < b]))
            tg = re.sub(r"^[^가-힣A-Za-z]+|[|ㅣ=]+$|^순화 및 표준화 대상(어)?\s*", "", tg).strip()
            rt = re.sub(r"^.*?표준화 용어\s*", "", rt)
            tg = fix_spacing(tg)
            if re.search(r"[가-힣]", tg) and re.search(r"[a-z]", tg):
                continue  # 한글 대상어에 소문자 로마자가 섞이면 OCR 잡음
            tg = re.sub(r"^(?![제각총본당귀전현타] )[가-힣] (?=[가-힣]{2})", "", tg)  # 번호 칸에서 넘어온 한 글자
            rt = " ".join(t for t in rt.split() if re.search(r"[가-힣]", t))
            if not re.search(r"[가-힣]", tg) and not re.fullmatch(r"[A-Z0-9&]{2,}( [가-힣]+)?", tg):
                continue
            if not re.search(r"[A-Za-z]", tg) and re.search(r"[A-Z]{2}", rt):
                continue
            if not tg or ocr_noisy(rt) or "대상어" in tg or not re.fullmatch(r"[가-힣A-Za-z0-9 ,/·*()-]+", tg):
                continue
            names = [t.strip() for t in tg.split(",") if t.strip()]
            standard = next((t for t in names if not t.endswith("*")), None)
            for t in names:
                if t.endswith("*"):  # 별표: 외래어 표기법에 맞지 않는 표기
                    if standard:
                        rows.append((t.rstrip("*").strip(), standard, "표기", src))
                    continue
                parts, answers_split = t.split("/"), rt.split("/")
                if len(parts) > 1 and len(parts) == len(answers_split):
                    rows += [(x.strip(), y.strip(" ,"), "순화", src) for x, y in zip(parts, answers_split)]
                elif "/" not in t:
                    rows.append((t, rt, "순화", src))
    return rows


# ---------------------------------------------------------------------------
# 행정문서 보고서(국립국어원 연구 보고서, 2021): 글자 추출이 되는 PDF


def report_text(pdf: Path) -> str:
    out = ["# 『행정문서 표현 개선 및 쉬운 공공언어 쓰기 지침 개발』(국립국어원, 2021) 본문",
           "",
           "사용자가 내려받은 PDF에서 뽑은 개인용 참고 자료. 배포하지 말 것. 국립국어원이 맡긴 연구 보고서라 공식 지침보다 무게가 낮다. [p.N]은 보고서에 찍힌 쪽수(없으면 PDF 쪽).",
           ""]
    for n in range(1, page_count(pdf) + 1):
        body = run(["pdftotext", "-layout", "-f", str(n), "-l", str(n), str(pdf), "-"])
        m = re.search(r"^\s*-\s*(\d+)\s*-\s*$", body, re.M)
        label = m.group(1) if m else f"PDF {n}"
        body = "\n".join(l.rstrip() for l in body.splitlines() if l.strip() and not re.fullmatch(r"\s*-\s*\d+\s*-\s*", l))
        out.append(f"\n[p.{label}]\n{body}")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------


# 다른 뜻으로 흔히 쓰여 목록에 넣으면 오탐이 큰 말
STOP = {"동일", "전수", "적기", "FARE", "AS 광고", "개수", "소인", "인바운드", "묶임", "묶여 있다, 묶이다", "기아", "글러브", "부자", "미리", "모타", "카라", "오바", "스탭", "소요", "제", "자", "불", "수위", "블록", "펀드"}


def usable(row: tuple[str, str, str, str], values: str) -> bool:
    term, right = row[0], row[1]
    if (not term or term in STOP or len(term) > 25 or term.endswith(".") or not right.strip()
            or re.match(r"^\d+\.\s|^\d+\s*\+", term) or "공공언어" in term):
        return False
    # 표의 칸이 붙어 읽혀 다듬은 말이 대상 칸에 들어간 경우를 거른다.
    if row[2] == "순화" and f" {term}" in values and term not in right:
        return False
    return True


def write_tsv(path: Path, rows: list[tuple[str, str, str, str]]) -> int:
    seen, lines = set(), ["# 대상\t다듬은 말·바른 표기\t종류\t출처"]
    values = " " + " ".join(r[1].replace(",", " ").replace("/", " ") for r in rows) + " "
    rows = [r for r in rows if usable(r, values)]
    for r in rows:
        key = (r[0], r[2])
        if r[0] and key not in seen and "\t" not in "".join(r):
            seen.add(key)
            lines.append("\t".join(r))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(lines) - 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--nikl", type=Path, help="국립국어원 『한눈에 알아보는 공공언어 바로 쓰기』 PDF")
    parser.add_argument("--guide", type=Path, help="국립국어원 『공공언어 감수 전문가 양성을 위한 지침서』(주교재) PDF")
    parser.add_argument("--report", type=Path, help="국립국어원 『행정문서 표현 개선 및 쉬운 공공언어 쓰기 지침 개발』 PDF")
    parser.add_argument("--bai", type=Path, help="(선택) 감사원 『품격 있는 공공언어 길잡이』 PDF")
    parser.add_argument("--skill-dir", type=Path, default=DEFAULT_SKILL_DIR, help="결과를 넣을 스킬 폴더")
    parser.add_argument("--no-ocr-text", "--no-bai-text", dest="no_ocr_text", action="store_true",
                        help="그림 PDF(--guide, --bai)의 본문 전체 OCR을 건너뛰고 목록만 만듦(빠름)")
    args = parser.parse_args()
    if not (args.nikl or args.guide or args.report or args.bai):
        parser.error("--nikl, --guide, --report, --bai 중 하나 이상을 지정하세요.")
    need("pdftotext", "poppler를 설치하세요(macOS: brew install poppler)")
    out = args.skill_dir.expanduser() / "references/local"
    out.mkdir(parents=True, exist_ok=True)

    if args.nikl:
        (out / "nikl-text.md").write_text(nikl_text(args.nikl), encoding="utf-8")
        n = write_tsv(out / "terms-nikl.tsv", nikl_index(args.nikl) + nikl_lists(args.nikl))
        print(f"nikl-text.md, terms-nikl.tsv({n}개 항목)")

    if args.report:
        (out / "report-text.md").write_text(report_text(args.report), encoding="utf-8")
        print("report-text.md")

    if args.guide or args.bai:
        need("tesseract", "tesseract와 한국어 데이터를 설치하세요(macOS: brew install tesseract tesseract-lang)")
        if "kor" not in run(["tesseract", "--list-langs"]):
            sys.exit("tesseract 한국어 데이터(kor)가 없습니다. tesseract-lang(또는 tesseract-ocr-kor)을 설치하세요.")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        if args.guide:
            n = write_tsv(out / "terms-guide.tsv", guide_terms(args.guide, tmp))
            print(f"terms-guide.tsv({n}개 항목)")
            if not args.no_ocr_text:
                (out / "guide-text.md").write_text(ocr_text(
                    args.guide, tmp, "『공공언어 감수 전문가 양성을 위한 지침서』(국립국어원, 2020)", GUIDE_OFFSET), encoding="utf-8")
                print("guide-text.md")
        if args.bai:
            n = write_tsv(out / "terms-bai.tsv", bai_tables(args.bai, tmp))
            print(f"terms-bai.tsv({n}개 항목)")
            if not args.no_ocr_text:
                (out / "bai-text.md").write_text(bai_text(args.bai, tmp), encoding="utf-8")
                print("bai-text.md")

    print(f"완료: {out}")


if __name__ == "__main__":
    main()
