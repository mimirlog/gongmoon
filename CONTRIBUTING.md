# 기여 안내

gongmoon에 관심을 가져 주셔서 고맙습니다. 잘못 고친 곳, 놓친 곳, 잘못 요약된 규정을 알려 주는 것만으로도 큰 도움이 됩니다.

## 이슈

- **교정이 틀렸을 때**: "교정 오류 신고" 양식을 씁니다. 원문 조각은 한두 문장이면 충분하고, 실명·연락처 같은 개인정보는 지우거나 `○○`로 바꿔 주세요.
- **스크립트 오류·설치 문제**: "버그 신고" 양식을 씁니다.
- **보안 문제**: 공개 이슈 대신 [SECURITY.md](SECURITY.md)의 방법으로 알려 주세요.
- 맞춤법·띄어쓰기·문장 부호 점검 자체의 문제는 [matchum](https://github.com/mimirlog/matchum) 저장소가 맡습니다.

## 개발 환경

파이썬 3.9 이상만 있으면 됩니다. 추가 패키지는 쓰지 않습니다(PDF를 읽을 때만 `pdftotext`가 필요).

```bash
git clone https://github.com/mimirlog/gongmoon.git
cd gongmoon
python3 -m unittest discover -s tests
```

## 테스트

| 명령 | 하는 일 |
|---|---|
| `python3 -m unittest discover -s tests` | 전체 테스트. matchum이 없으면 연동 약속 테스트는 건너뜁니다 |
| `MATCHUM_DIR=../matchum/plugins/matchum/skills/matchum python3 -m unittest discover -s tests` | matchum과 함께 약속 테스트까지 돌립니다. 형제 폴더 `../matchum`에 받아 두면 변수 없이도 찾습니다 |
| `python3 tests/eval_fixtures.py` | 평가용 예문(`tests/fixtures/`)으로 문서 종류별 탐지율과 오탐을 잽니다 |
| `python3 tests/eval_fixtures.py --show miss` | 놓친 항목을 보여 줍니다(`--show fp`는 오탐) |
| `python3 tests/eval_items.py 문제.jsonl --show miss` | 따로 만든 연습 문제 묶음(JSONL)으로 잽니다. 문제 파일은 저장소에 넣지 않습니다 |

CI는 풀 리퀘스트마다 Python 3.9, 3.11, 3.13에서 전체 테스트를 돌리고, matchum 저장소를 함께 받아 약속 테스트도 돌립니다.

## 점검 규칙(`check.py`)을 바꿀 때

1. `tests/test_check.py`에 잡아야 할 예(`MustCatch`)와 잡으면 안 되는 예(`MustNotFlag`)를 **함께** 넣습니다. 오탐을 막는 예가 없으면 규칙이 넓어지기 쉽습니다.
2. `python3 tests/eval_fixtures.py`를 바꾸기 전후로 돌려 탐지율이 떨어지거나 오탐이 늘지 않았는지 봅니다. 결과를 풀 리퀘스트에 적어 주세요.
3. 규범상 틀리지 않은 표현은 높음(오류) 등급으로 내지 않습니다. 확인이나 권장으로 냅니다.
4. 바뀐 내용을 `CHANGELOG.md`에 적습니다.

## 예문 규칙

- 테스트와 평가에 쓰는 예문은 **직접 지은 글만** 씁니다.
- 책(국립국어원·감사원 자료, 익힘책 포함)의 문장과 문제, 실제 공문·보도 자료의 원문, 다른 사람의 글은 옮기지 않습니다. 실제 사례에서 본 유형이라도 기관·사람·숫자를 바꿔 새로 지어 주세요.
- 기관 이름, 사람 이름, 연락처는 가상의 것(`○○구`, `홍길동`, `○○@○○.go.kr`)을 씁니다.
- 평가 예문은 `tests/fixtures/이름.md`와 정답 `이름.key.md`를 짝으로 둡니다. 정답 형식은 [tests/fixtures/README.md](tests/fixtures/README.md)에 있습니다. 정답 표의 원문 조각은 예문에 그대로 있어야 합니다.
- 요일을 적었으면 실제 달력과 맞는지 확인합니다.

## 공통 표 형식과 matchum 연동 약속을 바꿀 때

두 스킬은 [docs/matchum-gongmoon-contract.md](docs/matchum-gongmoon-contract.md)의 약속을 함께 지킵니다. 공통 표(`| # | 원문 | 수정 | 구분 | 근거 |`), 구분 세 가지(오류·통일·권장), matchum `check.py --json`의 필드와 등급이 여기에 들어갑니다.

1. 바꾸기 전에 두 저장소에 이슈를 열어 무엇을 왜 바꾸는지 적습니다.
2. 두 저장소 관리자가 합의하면 약속 문서의 버전과 변경 이력을 올리고, 두 저장소에 **같은 문서**를 넣습니다.
3. 두 저장소의 약속 테스트(gongmoon `tests/test_matchum_contract.py`, matchum 쪽 약속 테스트)를 함께 고칩니다.
4. 한쪽만 먼저 합치면 다른 쪽 CI가 깨질 수 있으므로, 두 풀 리퀘스트를 함께 합칩니다.

필드를 더하는 것은 허용하지만, 필드를 지우거나 이름을 바꾸는 것은 약속 개정이 필요합니다.

## 커밋과 풀 리퀘스트

- 개인정보, 로컬 경로(사용자 이름이 든 경로), PDF, `references/local/` 파일을 넣지 않습니다. `.gitignore`가 대부분 막지만, 올리기 전에 한 번 더 봐 주세요.
- 풀 리퀘스트 양식의 확인 항목을 채워 주세요.
- 기여한 내용은 이 저장소의 [MIT 라이선스](LICENSE)를 따릅니다.
