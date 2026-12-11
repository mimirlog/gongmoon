<p align="center">
  <h1 align="center">gongmoon (공문)</h1>
  <p align="center">기안문·보도 자료·공고문 같은 공문서를 공공언어 기준과 공문서 형식 규정에 맞춰 고치고, 고친 곳마다 근거를 밝히는 에이전트 스킬</p>
</p>

<p align="center">
  <a href="https://github.com/mimirlog/gongmoon/actions/workflows/ci.yml"><img src="https://github.com/mimirlog/gongmoon/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://github.com/mimirlog/gongmoon/releases"><img src="https://img.shields.io/github/v/release/mimirlog/gongmoon" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Agent%20Skills-Claude%20%7C%20Codex-8A2BE2" alt="Agent Skills">
</p>

<p align="center"><b>한국어</b> · <a href="README.en.md">English</a></p>

## 데모

직접 지은 짧은 기안문을 교정한 결과입니다. 점검 스크립트(`check.py --type 기안문`)가 후보 6개를 찾았고, 스킬이 이를 문서 종류에 맞게 판단해 아래처럼 정리했습니다.

**교정 전**

```text
1. 금번 주민 자치 역량 강화를 위하여 아래와 같이 교육을 실시하오니, 각 동에서는 담당자가 참석할 수 있도록 협조하여 주시기 바랍니다.
2. 교육 개요
  가. 일시: 2027.1.15(금) 오후 2시
  나. 장소: 구청 대강당
3. 참석자 명단은 1. 8.까지 이메일로 제출해 주시기 바랍니다.

붙임 : 교육 계획서 1부. 끝
```

**교정 결과**

```text
1. 이번 주민 자치 역량 강화를 위하여 아래와 같이 교육을 실시하오니, 각 동에서는 담당자가 참석할 수 있도록 협조하여 주시기 바랍니다.
2. 교육 개요
  가. 일시: 2027. 1. 15.(금) 14:00
  나. 장소: 구청 대강당
3. 참석자 명단은 1. 8.까지 전자 우편으로 제출해 주시기 바랍니다.

붙임  교육 계획서 1부.  끝.
```

**수정 내역**

| # | 원문 | 수정 | 구분 | 근거 |
|---|---|---|---|---|
| 1 | 2027.1.15(금) | 2027. 1. 15.(금) | 오류 | 행정업무규정 제7조⑤ — 연·월·일 자리에 온점 |
| 2 | 오후 2시 | 14:00 | 오류 | 행정업무규정 제7조⑤ — 24시각제 |
| 3 | 붙임 : | 붙임 | 오류 | 시행규칙 제4조④ — 쌍점 없이 띄움 |
| 4 | 1부. 끝 | 1부.  끝. | 오류 | 시행규칙 제4조⑤ — '끝' 뒤 마침표 |
| 5 | 금번 | 이번 | 권장 | 쉬운 말 — 어려운 한자어 |
| 6 | 이메일 | 전자 우편 | 권장 | 쉬운 말 — 외국어 |

`~하오니`, `~하시기 바랍니다` 같은 공문 관용 형식은 틀린 말이 아니어서 그대로 둡니다.

## Quick start

Claude Code에서:

```
/plugin marketplace add mimirlog/gongmoon
/plugin install gongmoon@gongmoon
```

그다음 "이 공문 공공언어 기준으로 교정해 줘"라고 요청하면 됩니다. claude.ai와 Codex는 아래 [설치](#설치)를 보세요.

## 무엇을 하나요

- **교정**: 문서 종류(기안문, 보도 자료, 공고문, 안내문, 보고서, 내부 규정)를 먼저 정하고, 형식·낱말·문장·태도를 차례로 봅니다. 고친 곳마다 근거를 표로 보여 줍니다.
- **작성**: 사용자가 준 정보로 공문서 초안을 씁니다. 기안문, 보도 자료, 공고문, 안내문, 보고서, 규정 개정안(개정문과 신구 조문 대비표)의 골격이 있습니다. 모르는 정보는 지어내지 않고 `○○`로 남기고, 사용자만 알 수 있는 것은 "확인할 점"으로 묻습니다.
- **파일 교정**: 한글(`.hwp`, `.hwpx`), 워드(`.docx`), PDF에서 글을 뽑아 교정합니다. 원본이 워드 파일이면 고친 내용을 **변경 내용 추적**으로 넣은 사본을 만듭니다(원본은 그대로). 한글 파일은 직접 고쳐 쓰지 않고 교정 결과를 답으로 줍니다.

## 설치

### Claude Code (플러그인)

```
/plugin marketplace add mimirlog/gongmoon
/plugin install gongmoon@gongmoon
```

### Claude Code (직접 복사)

```bash
git clone https://github.com/mimirlog/gongmoon.git
mkdir -p ~/.claude/skills
cp -r gongmoon/plugins/gongmoon/skills/gongmoon ~/.claude/skills/
```

### claude.ai

1. [Releases](https://github.com/mimirlog/gongmoon/releases)에서 `gongmoon.skill`을 내려받습니다. 저장소를 내려받았다면 `python3 scripts/package_skill.py --no-local`로 직접 만들 수도 있습니다.
2. claude.ai의 스킬 설정 화면에서 파일을 올립니다. 조직 계정이면 관리자가 스킬 기능을 허용해야 합니다.

### OpenAI Codex (CLI, ChatGPT 데스크탑앱)

```bash
git clone https://github.com/mimirlog/gongmoon.git
mkdir -p ~/.codex/skills
cp -r gongmoon/plugins/gongmoon/skills/gongmoon ~/.codex/skills/
```

- Codex 문서의 최신 안내는 `~/.agents/skills/`입니다. 쓰는 버전에서 위 폴더의 스킬이 보이지 않으면 그 폴더에 복사하세요.
- 복사한 뒤 Codex(데스크탑앱이면 앱 전체)를 다시 시작합니다. `/skills`로 목록을 확인하고, `$gongmoon`으로 직접 부를 수 있습니다.
- matchum과 함께 쓰려면 두 스킬을 같은 스킬 폴더에 나란히 둡니다.

## 사용 예시

**교정**

- "이 공문 공공언어 기준으로 교정해 줘"
- "보도 자료 초안인데 어려운 말이랑 번역 투 좀 다듬어 줘"
- "채용 공고문 형식 검토해 줘. 오류만 알려 줘"

**작성**

- "다음 내용으로 협조 요청 기안문 써 줘: …"
- "제5조 기한을 10일로 바꾸는 규정 개정안이랑 신구 조문 대비표 만들어 줘"

**파일**

- "이 hwp 파일 교정해 줘"
- "이 docx 고쳐서 변경 내용 추적으로 돌려줘"

요청이 스킬 설명과 맞으면 Claude나 Codex가 스킬을 알아서 불러옵니다. 꼭 적용하려면 스킬 이름을 말하세요(Codex에서는 `$gongmoon`).

점검 스크립트만 따로 쓸 수도 있습니다(파이썬 3.9 이상, 추가 설치 없음).

```bash
S=plugins/gongmoon/skills/gongmoon/scripts
python3 $S/check.py 공문.md --type 기안문        # 점검(.hwp·.hwpx·.docx·.pdf도 바로 받음)
python3 $S/extract.py 공문.hwp -o 공문.md        # 파일에서 글만 뽑기
python3 $S/apply_docx.py 공문.docx 수정.json -o 공문_교정.docx   # 변경 내용 추적 사본
```

- `.hwp`는 한글 97 이후 형식(HWP 5.x)을 읽습니다. 암호를 건 문서와 배포용 문서는 한글에서 `.hwpx`나 `.docx`로 저장해 주세요.
- `.pdf`를 읽으려면 `pdftotext`(poppler)가 있어야 합니다.
- `수정.json`은 `[{"find": "2026.12.1", "replace": "2026. 12. 1."}]` 꼴입니다. `"all": true`를 붙이면 같은 글을 모두 바꿉니다.

## 어떻게 동작하나

1. **점검 스크립트가 후보를 찾습니다.** `check.py`가 날짜·시각·금액·항목 기호·붙임·끝 표시 같은 형식 오류와 어려운 말, 번역 투 후보를 기계적으로 찾습니다. 등급은 높음·확인·통일·권장입니다.
2. **스킬 지침이 판단합니다.** 에이전트가 [SKILL.md](plugins/gongmoon/skills/gongmoon/SKILL.md)와 `references/`의 기준으로 후보를 확인하고, 스크립트가 못 보는 문장과 태도 문제를 더 봅니다. 네 갈래로 봅니다.
   - **형식**: 「행정업무의 운영 및 혁신에 관한 규정」과 시행규칙(날짜, 24시각제, 금액 한글 병기, 항목 기호, 붙임, `끝.`)
   - **낱말**: 「국어기본법」 제14조(한글 전용, 외국 글자는 괄호 안에), 어려운 한자어·외국어
   - **문장**: 번역 투, 명사 나열, 주어와 서술어 호응
   - **태도**: 권위적 표현, 차별적 표현, 독자 관점
3. **고친 곳을 셋으로 나눕니다.**

   | 구분 | 뜻 | 예 |
   |---|---|---|
   | 오류 | 규정이나 규범 위반 | `2026.12.8` → `2026. 12. 8.` |
   | 통일 | 둘 다 맞지만 한 문서 안에서 섞인 표기 | `주민자치`와 `주민 자치`를 한 꼴로 |
   | 권장 | 틀리지 않았지만 더 쉬운 표현 | `금번` → `이번` |

   책이 바꾸라고 권하지만 규범상 틀리지 않은 표현(`및`, `해당되다`, `지체 없이` 등)은 오류로 단정하지 않습니다. 기안문 형식(`끝.`, 24시각제, 금액 한글 병기)을 보도 자료나 안내문에 그대로 요구하지도 않습니다.
4. **본문에 넣을 것과 제안만 할 것을 나눕니다.** 오류·통일, 문법이 틀린 호응의 최소 수정, 짧은 구를 뜻 그대로 바꾸는 권장은 교정 결과 본문에 넣습니다. 문장 구조를 바꾸거나 무엇을 지우는 고침은 본문에 넣지 않고 표에만 적으며, 근거 끝에 `(제안)`을 붙입니다.
5. **고치지 않는 것도 있습니다.** 법령 이름과 인용문, 공식 명칭, 직접 인용, 공문 관용 형식은 그대로 둡니다. 재량을 의무로 바꾸는 것처럼 뜻이나 법적 효과가 달라질 수정은 하지 않고 "확인이 필요한 항목"으로 알립니다.

결과는 `문서 종류:` 한 줄과 `## 교정 결과`, `## 수정 내역`, `## 확인이 필요한 항목` 세 절로 나옵니다.

## matchum과 함께 쓰기

이 스킬은 공문서 형식과 공공언어 표현을 맡습니다. 맞춤법·띄어쓰기·문장 부호를 깊이 보려면 [matchum](https://github.com/mimirlog/matchum)을 함께 설치하세요. 함께 있으면 두 스킬의 점검 결과를 한 표(`| # | 원문 | 수정 | 구분 | 근거 |`)로 합쳐 보여 줍니다. 없으면 이 스킬에 든 간이 점검으로 봅니다. 두 스킬이 지키는 연동 약속은 [docs/matchum-gongmoon-contract.md](docs/matchum-gongmoon-contract.md)에 있습니다.

## 참고 자료 추가하기 (선택)

배포본에는 법령 조문, 문서 종류별 점검표, 표현 원칙과 대표 순화어만 들어 있습니다. 아래 책의 본문과 부록 목록은 저작권 때문에 **배포하지 않습니다**([NOTICE.md](NOTICE.md) 참고). PDF를 각자 구해 참고 자료를 만들면 점검 스크립트가 순화어 목록과 교정 사례를 함께 쓰고, 근거에 쪽수를 붙입니다.

| 옵션 | 자료 | 비고 |
|---|---|---|
| `--nikl` | 국립국어원, 『한눈에 알아보는 공공언어 바로 쓰기』 개정판(2022) | 주 기준 |
| `--guide` | 국립국어원, 『공공언어 감수 전문가 양성을 위한 지침서』(2020) | 주 기준. 문서 종류별 감수 길잡이 |
| `--report` | 국립국어원, 『행정문서 표현 개선 및 쉬운 공공언어 쓰기 지침 개발』(2021) | 보조 자료 |
| `--bai` | 감사원, 『품격 있는 공공언어 길잡이』(2019) | 선택 |

1. 필요한 프로그램을 설치합니다. `--guide`와 `--bai` 자료는 글자가 그림으로 되어 있어 OCR(tesseract)이 필요합니다.

   ```bash
   brew install poppler tesseract tesseract-lang                    # macOS
   sudo apt install poppler-utils tesseract-ocr tesseract-ocr-kor   # Ubuntu
   ```

2. 가진 자료의 옵션만 써서 참고 자료를 만듭니다.

   ```bash
   python3 scripts/build_references.py \
     --nikl "한눈에 알아보는 공공언어 바로 쓰기.pdf" \
     --guide "공공언어 감수 전문가 양성을 위한 지침서.pdf"
   ```

   - 기본으로 저장소 안 스킬 폴더에 `references/local/`이 생깁니다. 설치한 스킬에 바로 넣으려면 `--skill-dir ~/.claude/skills/gongmoon`(Claude Code)이나 `--skill-dir ~/.codex/skills/gongmoon`(Codex)을 붙입니다.
   - 그림 PDF 본문 전체 OCR은 몇 분 걸립니다. 목록만 필요하면 `--no-ocr-text`를 붙입니다.
   - OCR로 만든 목록에는 잘못 읽은 글자가 섞일 수 있어, 스킬은 이 목록을 후보로만 씁니다.

3. claude.ai에서 쓰려면 `python3 scripts/package_skill.py`로 `.skill` 파일을 다시 만들어 올립니다. 이 파일에는 책 내용이 들어 있으니 개인적으로만 쓰고 다시 배포하지 마세요.

`references/local/`과 PDF는 `.gitignore`에 들어 있어 커밋되지 않습니다.

## 한계와 FAQ

- **이 스킬이 고친 글은 그대로 내보내도 되나요?** 아닙니다. 에이전트의 판단이 섞이므로 놓치거나 잘못 고친 곳이 있을 수 있습니다. 수정 내역 표를 보고 담당자가 확인해 주세요.
- **어느 기준을 따르나요?** 법령(「국어기본법」, 「행정업무의 운영 및 혁신에 관한 규정」과 시행규칙)과 국립국어원 어문 규범입니다. 기관마다 따로 정한 서식이나 내부 지침은 모릅니다. 그런 지침이 있으면 요청에 함께 알려 주세요.
- **한글 파일을 바로 고쳐 주나요?** 아닙니다. `.hwp`·`.hwpx`는 읽기만 하고, 교정 결과는 답으로 줍니다. 워드 파일만 변경 내용 추적 사본을 만듭니다.
- **암호를 건 한글 문서나 그림으로 된 PDF는요?** 읽지 못합니다. 한글에서 `.hwpx`나 `.docx`로 저장하거나, 글자를 고를 수 있는 PDF로 바꿔 주세요.
- **문서를 어디로 보내나요?** 스크립트는 네트워크를 쓰지 않고 자기 컴퓨터의 파일만 다룹니다. 다만 교정 자체는 쓰는 에이전트(Claude, Codex)가 하므로 문서 내용은 그 서비스로 전달됩니다. 비공개 문서는 기관 지침을 따라 주세요.
- **국립국어원 공식 도구인가요?** 아닙니다. 개인 프로젝트이며 국립국어원, 감사원, 행정안전부와 관계가 없습니다.

## 기여

잘못 고치거나 놓친 곳은 이슈의 "교정 오류 신고" 양식으로 알려 주세요. 테스트 실행, 예문 규칙, 연동 약속을 바꾸는 절차는 [CONTRIBUTING.md](CONTRIBUTING.md)에, 보안 문제 신고는 [SECURITY.md](SECURITY.md)에 있습니다. 바뀐 내용은 [CHANGELOG.md](CHANGELOG.md)에 적습니다.

<details>
<summary>저장소 구조</summary>

```
.claude-plugin/marketplace.json        Claude Code 마켓플레이스 정의
plugins/gongmoon/
  .claude-plugin/plugin.json           플러그인 정보
  skills/gongmoon/
    SKILL.md                           스킬 본체(작업 흐름, 핵심 점검표)
    references/admin-rules.md          공문서 형식 법령 조문과 요약
    references/doc-types.md            문서 종류별 점검표
    references/style-rules.md          공공언어 표현 원칙과 대표 순화어
    references/templates.md            작성 모드 서식
    references/local/                  (선택) 책에서 만든 참고 자료, 배포하지 않음
    scripts/check.py                   기계적 점검 스크립트
    scripts/extract.py                 한글·워드·PDF에서 글 뽑기
    scripts/apply_docx.py              워드 변경 내용 추적 사본 만들기
scripts/
  build_references.py                  책 PDF → references/local/
  package_skill.py                     claude.ai용 .skill 파일 만들기
tests/                                 회귀 테스트, 연동 약속 테스트, 예문 평가
docs/matchum-gongmoon-contract.md      matchum 연동 약속
```

</details>

## 라이선스

- 저장소 작성자가 쓴 코드와 문서: [MIT](LICENSE)
- 법령 조문과 참고한 책: [NOTICE.md](NOTICE.md)
