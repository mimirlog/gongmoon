#!/usr/bin/env python3
"""연습 문제 묶음(JSONL)으로 check.py의 탐지율과 오탐을 잰다.

  python3 tests/eval_items.py 문제.jsonl [--type auto|기타|…] [--show miss|fp]

문제 한 줄 형식: {"id", "chapter", "problem", "answer", "fixes": [["원문 조각", "수정"], ...]}
- 탐지: 책이 고친 조각(fixes)마다, 스크립트 후보의 found가 그 조각과 겹치면 잡은 것으로 센다.
- 오탐: 책의 정답(answer)에 스크립트를 돌려 나온 후보 수(높음·통일만 센다; 확인·권장은 참고).
문제 자료는 저작물이라 저장소에 넣지 않는다(references/local처럼 사용자가 만든다).
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/gongmoon/skills/gongmoon/scripts"))
from check import check  # noqa: E402


DOC_TYPES = {"안내문": "안내문", "보도 자료": "보도자료", "법령문": "법령문", "보고서": "보고서", "기안문": "기안문", "공고문": "공고문"}


def norm(s: str) -> str:
    return "".join(s.split())


def hit(fragment: str, findings) -> bool:
    f = norm(fragment)
    for x in findings:
        g = norm(x.found)
        if g and f and (g in f or f in g):
            return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("items", type=Path)
    ap.add_argument("--type", default="auto", help="auto면 chapter로 문서 종류를 정함(모르면 기타)")
    ap.add_argument("--show", choices=["miss", "fp"])
    ap.add_argument("--no-local", action="store_true")
    a = ap.parse_args()
    by = collections.defaultdict(lambda: [0, 0, 0])  # 고칠 곳, 잡음, 정답 오탐
    for line in a.items.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        it = json.loads(line)
        dt = DOC_TYPES.get(it.get("chapter"), "기타") if a.type == "auto" else a.type
        found = check(it["problem"], dt, not a.no_local)
        row = by[it["chapter"]]
        for frag, rep in it["fixes"]:
            row[0] += 1
            if hit(frag, found):
                row[1] += 1
            elif a.show == "miss":
                print(f"MISS {it['id']}: {frag} → {rep}")
        fp = [x for x in check(it["answer"], dt, not a.no_local) if x.level in ("높음", "통일")]
        row[2] += len(fp)
        if a.show == "fp":
            for x in fp:
                print(f"FP   {it['id']}: [{x.level}] {x.kind}: {x.found} → {x.suggest}")
    tot = [sum(v[k] for v in by.values()) for k in range(3)]
    for ch, (n, h, fp) in sorted(by.items()) + [("전체", tot)]:
        print(f"{ch:10} 탐지 {h:3}/{n:3} ({h / max(n, 1):5.1%})  정답 오탐(높음·통일) {fp}")


if __name__ == "__main__":
    main()
