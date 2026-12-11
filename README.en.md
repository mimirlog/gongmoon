<p align="center">
  <h1 align="center">gongmoon (공문)</h1>
  <p align="center">An agent skill that proofreads Korean public-sector documents (official letters, press releases, public notices) against plain public language standards and the official document format rules, citing the basis for every change</p>
</p>

<p align="center">
  <a href="https://github.com/mimirlog/gongmoon/actions/workflows/ci.yml"><img src="https://github.com/mimirlog/gongmoon/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <a href="https://github.com/mimirlog/gongmoon/releases"><img src="https://img.shields.io/github/v/release/mimirlog/gongmoon" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Agent%20Skills-Claude%20%7C%20Codex-8A2BE2" alt="Agent Skills">
</p>

<p align="center"><a href="README.md">한국어</a> · <b>English</b></p>

> The skill works on Korean text and answers in Korean. This page explains it in English; the examples stay in Korean.

## Demo

A short official letter (기안문) written for this demo. The check script (`check.py --type 기안문`) found six candidates, and the skill judged them for this document type and produced the result below.

**Before**

```text
1. 금번 주민 자치 역량 강화를 위하여 아래와 같이 교육을 실시하오니, 각 동에서는 담당자가 참석할 수 있도록 협조하여 주시기 바랍니다.
2. 교육 개요
  가. 일시: 2027.1.15(금) 오후 2시
  나. 장소: 구청 대강당
3. 참석자 명단은 1. 8.까지 이메일로 제출해 주시기 바랍니다.

붙임 : 교육 계획서 1부. 끝
```

**After**

```text
1. 이번 주민 자치 역량 강화를 위하여 아래와 같이 교육을 실시하오니, 각 동에서는 담당자가 참석할 수 있도록 협조하여 주시기 바랍니다.
2. 교육 개요
  가. 일시: 2027. 1. 15.(금) 14:00
  나. 장소: 구청 대강당
3. 참석자 명단은 1. 8.까지 전자 우편으로 제출해 주시기 바랍니다.

붙임  교육 계획서 1부.  끝.
```

**Change list** (the skill's output is in Korean; English glosses added here)

| # | Original | Fix | Type | Basis |
|---|---|---|---|---|
| 1 | 2027.1.15(금) | 2027. 1. 15.(금) | 오류 (error) | Administrative Affairs Regulation, Art. 7(5): periods after year, month, day |
| 2 | 오후 2시 | 14:00 | 오류 (error) | Same article: 24-hour clock |
| 3 | 붙임 : | 붙임 | 오류 (error) | Enforcement Rule, Art. 4(4): no colon after "attachment" |
| 4 | 1부. 끝 | 1부.  끝. | 오류 (error) | Enforcement Rule, Art. 4(5): period after the end mark "끝" |
| 5 | 금번 | 이번 | 권장 (suggestion) | Plain words: hard Sino-Korean word |
| 6 | 이메일 | 전자 우편 | 권장 (suggestion) | Plain words: loan word |

Set phrases of official letters such as `~하오니` and `~하시기 바랍니다` are not errors, so they stay as they are.

## Quick start

In Claude Code:

```
/plugin marketplace add mimirlog/gongmoon
/plugin install gongmoon@gongmoon
```

Then ask, for example, "이 공문 공공언어 기준으로 교정해 줘" ("Proofread this letter against public language standards"). For claude.ai and Codex, see [Install](#install).

## What it does

- **Proofreading**: decides the document type first (official letter, press release, public notice, guide, report, internal regulation), then checks format, words, sentences, and tone in that order. Every change comes with its basis in a table.
- **Drafting**: writes a first draft from the information you give. It has outlines for official letters, press releases, public notices, guides, reports, and regulation amendments (amendment text plus an old/new comparison table). It never invents missing facts: it leaves `○○` and lists what only you can confirm.
- **Files**: extracts text from Hangul (`.hwp`, `.hwpx`), Word (`.docx`), and PDF files. For Word files it makes a copy with the fixes inserted as **tracked changes** (the original is left untouched). Hangul files are read only; the result comes back as an answer.

## Install

### Claude Code (plugin)

```
/plugin marketplace add mimirlog/gongmoon
/plugin install gongmoon@gongmoon
```

### Claude Code (manual copy)

```bash
git clone https://github.com/mimirlog/gongmoon.git
mkdir -p ~/.claude/skills
cp -r gongmoon/plugins/gongmoon/skills/gongmoon ~/.claude/skills/
```

### claude.ai

1. Download `gongmoon.skill` from [Releases](https://github.com/mimirlog/gongmoon/releases). From a clone you can also build it with `python3 scripts/package_skill.py --no-local`.
2. Upload the file in claude.ai's skill settings. On an organization account, an admin has to allow skills.

### OpenAI Codex (CLI, ChatGPT desktop app)

```bash
git clone https://github.com/mimirlog/gongmoon.git
mkdir -p ~/.codex/skills
cp -r gongmoon/plugins/gongmoon/skills/gongmoon ~/.codex/skills/
```

- Current Codex docs point to `~/.agents/skills/`. If your version does not see the skill in the folder above, copy it there.
- Restart Codex (the whole app, for the desktop app). Check with `/skills`, and call it directly with `$gongmoon`.
- To use it with matchum, put both skills side by side in the same skills folder.

## Usage examples

**Proofreading**

- "이 공문 공공언어 기준으로 교정해 줘" (Proofread this letter against public language standards)
- "보도 자료 초안인데 어려운 말이랑 번역 투 좀 다듬어 줘" (Smooth out hard words and translationese in this press release draft)
- "채용 공고문 형식 검토해 줘. 오류만 알려 줘" (Check the format of this job notice; errors only)

**Drafting**

- "다음 내용으로 협조 요청 기안문 써 줘: …" (Write a request-for-cooperation letter with this content: …)
- "제5조 기한을 10일로 바꾸는 규정 개정안이랑 신구 조문 대비표 만들어 줘" (Draft an amendment changing the deadline in Article 5 to 10 days, with an old/new comparison table)

**Files**

- "이 hwp 파일 교정해 줘" (Proofread this .hwp file)
- "이 docx 고쳐서 변경 내용 추적으로 돌려줘" (Fix this .docx and return it with tracked changes)

When a request matches the skill description, Claude or Codex loads the skill on its own. To make sure it is used, name the skill (in Codex, `$gongmoon`).

The scripts also work on their own (Python 3.9+, no extra packages).

```bash
S=plugins/gongmoon/skills/gongmoon/scripts
python3 $S/check.py letter.md --type 기안문          # check (.hwp, .hwpx, .docx, .pdf accepted directly)
python3 $S/extract.py letter.hwp -o letter.md        # extract text only
python3 $S/apply_docx.py letter.docx edits.json -o letter_fixed.docx   # tracked-changes copy
```

- `.hwp` support covers the HWP 5.x format (Hangul 97 and later). Save password-protected or distribution-locked documents as `.hwpx` or `.docx` in Hangul first.
- Reading `.pdf` needs `pdftotext` (poppler).
- `edits.json` looks like `[{"find": "2026.12.1", "replace": "2026. 12. 1."}]`. Add `"all": true` to replace every occurrence.

## How it works

1. **The check script finds candidates.** `check.py` mechanically finds format errors (dates, times, amounts, item markers, attachments, the end mark) and candidates for hard words and translationese. Levels are 높음 (high), 확인 (check), 통일 (consistency), and 권장 (suggestion).
2. **The skill instructions decide.** The agent checks the candidates against [SKILL.md](plugins/gongmoon/skills/gongmoon/SKILL.md) and `references/`, and looks for sentence and tone problems the script cannot see. It works in four areas:
   - **Format**: the Regulation on Administrative Affairs and its Enforcement Rule (dates, 24-hour time, amounts written in Hangul too, item markers, attachments, `끝.`)
   - **Words**: Framework Act on the Korean Language, Art. 14 (Hangul only, foreign script only in parentheses), hard Sino-Korean words and loan words
   - **Sentences**: translationese, noun stacking, subject–predicate agreement
   - **Tone**: authoritarian and discriminatory expressions, the reader's point of view
3. **Each change gets one of three types.**

   | Type | Meaning | Example |
   |---|---|---|
   | 오류 (error) | Breaks a regulation or a language norm | `2026.12.8` → `2026. 12. 8.` |
   | 통일 (consistency) | Both forms are correct, but the document mixes them | `주민자치` and `주민 자치` made one form |
   | 권장 (suggestion) | Not wrong, but a plainer expression exists | `금번` → `이번` |

   Expressions that guidebooks advise against but that are not wrong under the norms (`및`, `해당되다`, `지체 없이`, …) are never called errors. Letter-only format rules (`끝.`, 24-hour time, amounts in Hangul) are not forced on press releases or guides.
4. **Applied vs. suggested.** Errors, consistency fixes, minimal fixes to broken subject–predicate agreement, and suggestions that swap a short phrase without changing its meaning go into the corrected text. Changes that restructure a sentence or delete anything stay in the table only, marked `(제안)` (proposal) at the end of the basis.
5. **What it leaves alone.** Law titles and quoted provisions, official names, direct quotations, and set phrases of official letters stay as they are. Fixes that would change the meaning or legal effect (turning "may" into "must", for example) are not made; they go to the "needs confirmation" section instead.

The output is one `문서 종류:` (document type) line and three sections: `## 교정 결과` (corrected text), `## 수정 내역` (change list), `## 확인이 필요한 항목` (needs confirmation).

## Using it with matchum

This skill covers document format and public language. For deeper spelling, spacing, and punctuation checks, install [matchum](https://github.com/mimirlog/matchum) as well. With both installed, their results are merged into one table (`| # | 원문 | 수정 | 구분 | 근거 |`). Without matchum, this skill runs its own light check. The contract both skills keep is in [docs/matchum-gongmoon-contract.md](docs/matchum-gongmoon-contract.md) (Korean).

## Adding reference material (optional)

The distribution contains only law text, per-type checklists, style principles, and a short list of plain-word replacements. The text and appendix lists of the books below are copyrighted and are **not distributed** (see [NOTICE.md](NOTICE.md)). If you obtain the PDFs yourself and build reference files from them, the check script also uses their word lists and correction cases and cites page numbers.

| Option | Source | Note |
|---|---|---|
| `--nikl` | National Institute of Korean Language (NIKL), *한눈에 알아보는 공공언어 바로 쓰기*, revised ed. (2022) | Main source |
| `--guide` | NIKL, *공공언어 감수 전문가 양성을 위한 지침서* (2020) | Main source; review guide per document type |
| `--report` | NIKL, *행정문서 표현 개선 및 쉬운 공공언어 쓰기 지침 개발* (2021) | Supplementary |
| `--bai` | Board of Audit and Inspection, *품격 있는 공공언어 길잡이* (2019) | Optional |

1. Install the tools. The `--guide` and `--bai` books are scanned images, so they need OCR (tesseract).

   ```bash
   brew install poppler tesseract tesseract-lang                    # macOS
   sudo apt install poppler-utils tesseract-ocr tesseract-ocr-kor   # Ubuntu
   ```

2. Build the references with the options for the books you have.

   ```bash
   python3 scripts/build_references.py \
     --nikl "한눈에 알아보는 공공언어 바로 쓰기.pdf" \
     --guide "공공언어 감수 전문가 양성을 위한 지침서.pdf"
   ```

   - By default this creates `references/local/` in the skill folder inside the repository. To write into an installed skill, add `--skill-dir ~/.claude/skills/gongmoon` (Claude Code) or `--skill-dir ~/.codex/skills/gongmoon` (Codex).
   - Full-text OCR of scanned PDFs takes a few minutes. Add `--no-ocr-text` if you only need the lists.
   - OCR lists may contain misread characters, so the skill treats them as candidates only.

3. For claude.ai, rebuild the `.skill` file with `python3 scripts/package_skill.py` and upload it. That file contains book content: keep it for personal use and do not redistribute it.

`references/local/` and PDFs are in `.gitignore` and are never committed.

## Limitations and FAQ

- **Can I send the corrected text as is?** No. The agent's judgment is involved, so it can miss things or get them wrong. Have the person in charge review the change list.
- **Which standards does it follow?** The laws (Framework Act on the Korean Language, Regulation on Administrative Affairs and its Enforcement Rule) and the NIKL language norms. It does not know your institution's own templates or internal guidelines; mention them in the request if you have any.
- **Does it edit Hangul files directly?** No. `.hwp` and `.hwpx` are read only, and the result comes back as an answer. Only Word files get a tracked-changes copy.
- **Password-protected Hangul files or scanned PDFs?** They cannot be read. Save as `.hwpx` or `.docx` in Hangul, or use a PDF with selectable text.
- **Where does my document go?** The scripts use no network and only touch files on your machine. The proofreading itself is done by the agent you use (Claude, Codex), so the document content is sent to that service. Follow your institution's rules for non-public documents.
- **Is this an official NIKL tool?** No. It is a personal project with no affiliation with NIKL, the Board of Audit and Inspection, or the Ministry of the Interior and Safety.

## Contributing

Report wrong or missed corrections with the "교정 오류 신고" (correction report) issue form. See [CONTRIBUTING.md](CONTRIBUTING.md) for running tests, example-text rules, and how to change the matchum contract, and [SECURITY.md](SECURITY.md) for reporting security issues. Changes are recorded in [CHANGELOG.md](CHANGELOG.md). These documents are in Korean.

<details>
<summary>Repository layout</summary>

```
.claude-plugin/marketplace.json        Claude Code marketplace definition
plugins/gongmoon/
  .claude-plugin/plugin.json           plugin metadata
  skills/gongmoon/
    SKILL.md                           the skill (workflow, core checklist)
    references/admin-rules.md          format regulations and summaries
    references/doc-types.md            checklist per document type
    references/style-rules.md          public language principles and plain-word list
    references/templates.md            drafting templates
    references/local/                  (optional) references built from books, not distributed
    scripts/check.py                   mechanical check script
    scripts/extract.py                 text extraction from Hangul, Word, PDF
    scripts/apply_docx.py              tracked-changes copy for Word
scripts/
  build_references.py                  book PDFs → references/local/
  package_skill.py                     build the .skill file for claude.ai
tests/                                 regression tests, contract tests, example evaluation
docs/matchum-gongmoon-contract.md      matchum contract
```

</details>

## License

- Code and documents written by the repository author: [MIT](LICENSE)
- Law text and referenced books: [NOTICE.md](NOTICE.md)
