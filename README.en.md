# srt-cn-translate · Subtitle translation pipeline

[![CI](https://github.com/c990china/srt-cn-translate/actions/workflows/ci.yml/badge.svg)](https://github.com/c990china/srt-cn-translate/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![PyPI](https://img.shields.io/pypi/v/srt-cn-translate)](https://pypi.org/project/srt-cn-translate/)

**Turn a foreign-language `.srt` into two deliverables — a Chinese-only track and an English + Chinese bilingual track — keeping the source cue numbers and timecodes 100% intact, with machine checks at every step.**

[中文说明](README.md) · [Contributing](CONTRIBUTING.md)

One `.srt` in, two files out: `*.zh-CN.srt` (Chinese only) and `*.zh-en.srt` (bilingual). The pipeline covers finding existing Chinese subtitles to use as a reference, checking them for timeline drift, aligning reference translations to your track, batch review/translation, assembly and independent verification.

> **No third-party dependencies**: pure standard library (`re/os/sys/json/argparse/difflib`), Python 3.9+.

## Install

```bash
pip install srt-cn-translate            # pip
uvx srt-cn-translate probe "target.[eng].srt"   # uv: run without installing

# or, with no installation at all (useful when an AI assistant follows SKILL.md):
git clone https://github.com/c990china/srt-cn-translate.git
python srt-cn-translate/scripts/srt_tools.py probe "target.[eng].srt"
```

All three invocation styles are equivalent: `srt-cn-translate <cmd>`, `python -m srt_cn_translate <cmd>`, `python scripts/srt_tools.py <cmd>`.

## Output rules

| File | Content | Name |
|---|---|---|
| English track | English only | the source file |
| Chinese track | Chinese only | `<source without language suffix>.zh-CN.srt` |
| Bilingual track | English line(s) + Chinese line(s) | `<source without language suffix>.zh-en.srt` |

1. Cue numbers and timecodes are taken **unchanged** from the source track — nothing merged, split, added or removed.
2. **UTF-8 with BOM**, **CRLF** line endings.
3. Chinese lines use **full-width punctuation** only; half-width `,` `.` `?` `!` `;` in the body must be zero.
4. At most 2 lines per cue, about 32 characters per line.
5. The bilingual track is a **strict mechanical concatenation**: `bilingual lines == source English lines + Chinese lines`, English first.
6. One half-width space between Chinese and Latin letters/digits (`118 万`).

## Quick start

```bash
srt-cn-translate probe  "target.[eng].srt"                 # health check: cue count, BOM, CRLF, timecodes
srt-cn-translate probe  "target.[eng].srt" "ref_chs.srt"   # compare against an existing Chinese subtitle
srt-cn-translate align  "target.[eng].srt" \
        --ref-bilingual ref_bi.srt --ref-chs ref_zh.srt --out _work   # align references, export work batches

# → review/translate _work/batches/batch_XX.txt and write _work/zh/batch_XX.json
#   in the form {"cue number": ["line 1", "line 2"]}

srt-cn-translate assemble "target.[eng].srt" --zh _work/zh --base "Movie.2021.1080p.GROUP"   # build both tracks
srt-cn-translate verify  "target.[eng].srt" "Movie.2021.1080p.GROUP.zh-CN.srt" \
                                     "Movie.2021.1080p.GROUP.zh-en.srt"   # independent check; exit 0 / 1
```

**Rule of thumb**: existing subtitles are references, not replacements. They are usually cut from a different release (timeline drift, dropped sound-effect cues) and contain their own mistranslations — always retranslate against your English track.

## The four subcommands

| Command | What it does |
|---|---|
| `probe` | Health check: cue count, encoding, BOM, line endings, first/last timecode, lines per cue, punctuation. Accepts several files for side-by-side comparison. |
| `align` | Strips speaker labels and `[SOUND EFFECTS]`, lowercases, then aligns the reference and target tracks word by word with `difflib.SequenceMatcher`. Exports work batches of 250 cues and `aligned.json`. |
| `assemble` | Joins the translation JSON files into `.zh-CN.srt` and `.zh-en.srt` (BOM + CRLF). Refuses to write anything if any cue is missing a translation. |
| `verify` | Re-reads all three files from disk **independently** and checks cue count, numbering, timecodes, BOM, CRLF, bilingual concatenation, line count, punctuation and empty translations. |

`verify` never trusts in-memory state from `assemble` — a check that self-certifies always passes, even when the output is wrong.

## Use as a library

```python
from srt_cn_translate.srt_tools import read_srt, norm_en, align_map

bom, crlf, cues = read_srt("target.[eng].srt")   # cues = [{'idx': '1', 'time': '…', 'body': […]}, …]
```

## Field record

One full delivery: **1990 cues, about 2800 Chinese lines, zero half-width punctuation, longest line 30 characters, average 8.8 characters, bilingual concatenation 1990/1990 exact.**

The pitfalls hit along the way (SubHD download links, splitting bilingual cues, `re.split` dropping Chinese) and how they were solved are documented in [SKILL.md](SKILL.md) (Chinese).

## Contributing

Please [open an issue from a template](https://github.com/c990china/srt-cn-translate/issues/new/choose). To work on the code: `pip install -e ".[dev]"`, then `pytest`. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) · Copyright (c) 2026 c990china
