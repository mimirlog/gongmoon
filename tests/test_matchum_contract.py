"""matchum 연동 약속 테스트(docs/matchum-gongmoon-contract.md §4.2).

  python3 -m unittest tests.test_matchum_contract

gongmoon이 실제로 기대는 matchum의 형태를 실제 matchum을 놓고 확인한다.
matchum 위치: 환경 변수 MATCHUM_DIR → 형제 저장소 ../matchum/plugins/matchum/skills/matchum.
찾지 못하면 건너뛴다(실패 아님).
"""

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GONGMOON_CHECK = ROOT / "plugins/gongmoon/skills/gongmoon/scripts/check.py"
FIXTURES = [("press3.md", "보도자료"), ("guide3.md", "안내문"), ("giangmun.md", "기안문")]
FIELDS = {"line": int, "level": str, "kind": str, "found": str, "suggest": str, "basis": str, "in_quote": bool}
LEVELS = {"높음", "확인", "통일"}
SECTIONS = ["## 교정 결과", "## 수정 내역", "## 확인이 필요한 항목"]
TABLE_HEAD = "| # | 원문 | 수정 | 구분 | 근거 |"


def find_matchum():
    env = os.environ.get("MATCHUM_DIR")
    cands = [Path(env)] if env else [ROOT.parent / "matchum/plugins/matchum/skills/matchum"]
    return next((p for p in cands if (p / "SKILL.md").is_file()), None)


def violation(sect, msg):
    return f"연동 약속 위반(§{sect}): {msg}"


def run_json(script, path, *extra):
    r = subprocess.run([sys.executable, str(script), str(path), "--json", *extra],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout, r.stderr


class MatchumContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = find_matchum()
        if cls.dir is None:
            raise unittest.SkipTest("matchum을 찾지 못함(MATCHUM_DIR 또는 ../matchum) — 약속 테스트 건너뜀")
        cls.skill = (cls.dir / "SKILL.md").read_text(encoding="utf-8")
        cls.check = cls.dir / "scripts" / "check.py"

    def test_skill_md(self):
        lines = self.skill.splitlines()
        self.assertTrue("## 핵심 점검표" in lines, violation("2.2", "SKILL.md에 '## 핵심 점검표' 절이 없음"))
        pos = []
        for s in SECTIONS:
            self.assertTrue(s in lines, violation("2.2", f"출력 절 '{s}'이 없음"))
            pos.append(lines.index(s))
        self.assertEqual(pos, sorted(pos), violation("2.2", f"출력 절 순서가 {SECTIONS}가 아님"))
        self.assertTrue(TABLE_HEAD in self.skill, violation("2.2", f"수정 내역 표 머리 '{TABLE_HEAD}'가 없음"))

    def test_check_json_and_merge(self):
        self.assertTrue(self.check.is_file(), violation("2.1", "scripts/check.py가 없음"))
        for name, doc_type in FIXTURES:
            path = ROOT / "tests/fixtures" / name
            with self.subTest(fixture=name):
                code, out, err = run_json(self.check, path)
                self.assertEqual(code, 0, violation("2.3", f"matchum check.py 종료 코드 {code}: {err[-300:]}"))
                try:
                    m = json.loads(out)
                except ValueError:
                    self.fail(violation("2.3", f"matchum --json 출력이 JSON이 아님: {out[:200]}"))
                self.assertIsInstance(m, list, violation("2.3", "matchum --json 출력이 배열이 아님"))
                for x in m:
                    for f, t in FIELDS.items():
                        self.assertIn(f, x, violation("2.3", f"필드 '{f}' 없음: {x}"))
                        self.assertIsInstance(x[f], t, violation("2.3", f"필드 '{f}'의 형이 {t.__name__}가 아님: {x}"))
                    self.assertIn(x["level"], LEVELS, violation("2.3", f"level '{x['level']}'은 약속에 없는 값"))

                code, out, err = run_json(GONGMOON_CHECK, path, "--type", doc_type, "--no-local")
                self.assertEqual(code, 0, violation("3", f"gongmoon check.py 종료 코드 {code}: {err[-300:]}"))
                g = json.loads(out)
                self.assertIsInstance(g, list)

                # 같은 줄·같은 found는 한 줄로 합칠 수 있어야 한다(§3, §4.2-3)
                merged = {}
                for src, items in (("gongmoon", g), ("matchum", m)):
                    for x in items:
                        self.assertIsInstance(x["line"], int, violation("4.2", f"{src} line이 정수가 아님: {x}"))
                        self.assertIsInstance(x["found"], str, violation("4.2", f"{src} found가 문자열이 아님: {x}"))
                        merged.setdefault((x["line"], x["found"]), []).append(src)
                self.assertLessEqual(len(merged), len(g) + len(m))


if __name__ == "__main__":
    unittest.main()
