#!/usr/bin/env python3
"""claude.ai에 올릴 수 있는 .skill 파일을 만든다.

사용법
  python scripts/package_skill.py            # dist/gongmoon.skill
  python scripts/package_skill.py --no-local # references/local/은 빼고 묶기

공개 배포(Releases)용 파일은 반드시 --no-local로 만든다.

references/local/이 있으면 기본적으로 함께 묶는다. 이렇게 만든 파일에는
국립국어원·감사원 책의 본문과 목록이 들어 있으므로 개인적으로만 쓰고 다시 배포하지 않는다.
"""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugins/gongmoon/skills/gongmoon"
DIST = ROOT / "dist"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-local", action="store_true", help="references/local/을 넣지 않는다")
    args = parser.parse_args()

    DIST.mkdir(exist_ok=True)
    target = DIST / "gongmoon.skill"
    count = 0
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(SKILL.rglob("*")):
            relative = path.relative_to(SKILL)
            if path.is_dir() or path.name == ".DS_Store" or "__pycache__" in relative.parts or path.suffix == ".pyc":
                continue
            if args.no_local and relative.parts[:2] == ("references", "local"):
                continue
            archive.write(path, Path("gongmoon") / relative)
            count += 1
    print(f"{target.relative_to(ROOT)} ({count}개 파일)")


if __name__ == "__main__":
    main()
