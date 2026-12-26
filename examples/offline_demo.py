#!/usr/bin/env python3
"""Offline synthetic demo for srt-cn-translate (no network, no paid APIs).

Synthesizes a tiny English SRT (covering zero start, millisecond carry,
overlapping cues, and adjacent cues) plus a small GBK-encoded reference
Chinese SRT, runs probe -> align -> assemble -> verify with a stubbed
translator dictionary, and prints the results.

Run offline from the repository root:
    python examples/offline_demo.py
    python examples/offline_demo.py --out ./_demo_out
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

try:
    from srt_cn_translate.srt_tools import main as cli_main
except ImportError:
    sys.path.insert(0, os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
    from srt_cn_translate.srt_tools import main as cli_main


SYNTHETIC_EN_CUES = [
    ("1", "00:00:00,000 --> 00:00:02,000", ["The game starts now."]),
    ("2", "00:00:01,500 --> 00:00:04,000", ["-MICK: Hold the line!"]),
    ("3", "00:00:04,000 --> 00:00:06,000", ["[DOOR SLAMS]", "Nobody moves."]),
    ("4", "00:00:59,999 --> 00:01:01,500", ["Crossed the minute mark."]),
]

# Synthetic GBK-encoded bilingual reference track (used to demonstrate align)
SYNTHETIC_REF_BILINGUAL = [
    ("1", "00:00:00,000 --> 00:00:02,000", ["比赛现在开始。", "The game starts now."]),
    ("2", "00:00:01,500 --> 00:00:04,000", ["守住防线！", "Hold the line!"]),
    ("3", "00:00:04,000 --> 00:00:06,000", ["谁也别动。", "Nobody moves."]),
    ("4", "00:00:59,999 --> 00:01:01,500", ["跨过整分钟了。", "Crossed the minute mark."]),
]

# Stubbed/mocked translator output (zero network, zero API calls)
STUB_TRANSLATIONS = {
    "1": ["比赛现在开始。"],
    "2": ["-MICK: 守住防线！"],
    "3": ["[DOOR SLAMS]", "谁也别动。"],
    "4": ["跨过整分钟了。"],
}


def format_srt(cues):
    blocks = ["\r\n".join([idx, tc, *lines]) for idx, tc, lines in cues]
    return "\r\n\r\n".join(blocks) + "\r\n"


def run_demo(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    target = out / "demo.[eng].srt"
    ref_chs = out / "demo_ref_gbk.srt"
    work = out / "_work"
    zh_dir = work / "zh"
    zh_dir.mkdir(parents=True, exist_ok=True)
    base = out / "demo"

    # Write synthetic fixtures (source UTF-8, reference GBK bilingual)
    target.write_bytes(format_srt(SYNTHETIC_EN_CUES).encode("utf-8"))
    ref_chs.write_bytes(format_srt(SYNTHETIC_REF_BILINGUAL).encode("gbk"))
    (zh_dir / "batch_01.json").write_text(
        json.dumps(STUB_TRANSLATIONS, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("=== Step 1: probe (source UTF-8 + reference GBK bilingual) ===")
    cli_main(["probe", str(target), str(ref_chs)])

    print("\n=== Step 2: align ===")
    cli_main(["align", str(target), "--ref-bilingual", str(ref_chs), "--out", str(work)])

    print("\n=== Step 3: assemble (with stubbed translator JSON) ===")
    cli_main(["assemble", str(target), "--zh", str(zh_dir), "--base", str(base)])

    zh_out = str(base) + ".zh-CN.srt"
    bi_out = str(base) + ".zh-en.srt"

    print("\n=== Step 4: verify (independent disk read) ===")
    rc = cli_main(["verify", str(target), zh_out, bi_out])
    if rc != 0:
        raise SystemExit(rc)

    print("\nDemo completed offline. Output files:")
    print(f"  {zh_out}")
    print(f"  {bi_out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Offline synthetic demo for srt-cn-translate")
    ap.add_argument("--out", help="Directory to keep generated demo files (default: temp dir)")
    args = ap.parse_args(argv)

    if args.out:
        return run_demo(args.out)
    with tempfile.TemporaryDirectory(prefix="srt_cn_demo_") as tmp:
        return run_demo(tmp)


if __name__ == "__main__":
    sys.exit(main())
