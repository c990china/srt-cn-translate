"""离线合成边界测试：时间轴边界、编码、空字幕、重叠字幕。

所有夹具都在内存或 tmp_path 中现造，不访问网络、不调用真实翻译 API。
"""
import json
from pathlib import Path

import pytest
from conftest import write_zh_json

from srt_cn_translate.srt_tools import main, read_srt, t2ms, write_srt


def _write_raw(path, text, encoding="utf-8", bom=False):
    if bom and encoding == "utf-8":
        data = b"\xef\xbb\xbf" + text.encode("utf-8")
    else:
        data = text.encode(encoding)
    path.write_bytes(data)
    return path


def _assemble_and_verify(tmp_path, src_path, translations):
    zh_dir = write_zh_json(tmp_path / "zh", translations)
    base = tmp_path / "out"
    main(["assemble", str(src_path), "--zh", str(zh_dir), "--base", str(base)])
    zh_path = Path(str(base) + ".zh-CN.srt")
    bi_path = Path(str(base) + ".zh-en.srt")
    rc = main(["verify", str(src_path), str(zh_path), str(bi_path)])
    return rc, zh_path, bi_path


# ---------------------------------------------------------------- 1. 时间轴边界

def test_t2ms_zero_and_very_long_timestamps():
    assert t2ms("00:00:00,000") == 0
    assert t2ms("99:59:59,999") == ((99 * 60 + 59) * 60 + 59) * 1000 + 999
    assert t2ms("100:05:00,123") == ((100 * 60 + 5) * 60) * 1000 + 123
    assert t2ms("1234:56:07,890") == ((1234 * 60 + 56) * 60 + 7) * 1000 + 890


def test_t2ms_millisecond_carries():
    assert t2ms("00:00:59,999") + 1 == t2ms("00:01:00,000")
    assert t2ms("00:59:59,999") + 1 == t2ms("01:00:00,000")
    assert t2ms("23:59:59,999") + 1 == t2ms("24:00:00,000")
    # 兼容小数点毫秒分隔符
    assert t2ms("00:00:59.999") + 1 == t2ms("00:01:00.000")


def test_timeline_edges_preserved_through_pipeline(tmp_path, capsys):
    cues = [
        ("1", "00:00:00,000 --> 00:00:01,000", "Zero start."),
        ("2", "00:00:59,999 --> 00:01:00,500", "Minute carry."),
        ("3", "00:00:10,000 --> 00:00:05,000", "End before start."),
        ("4", "00:00:05,000 --> 00:00:05,000", "Zero duration."),
        ("5", "00:00:02,000 --> 00:00:03,000", "Out of order."),
        ("6", "100:00:00,000 --> 100:05:00,999", "Very long timestamp."),
    ]
    text = "\r\n\r\n".join(f"{i}\r\n{t}\r\n{body}" for i, t, body in cues) + "\r\n"
    src = _write_raw(tmp_path / "edges.srt", text)

    translations = {
        "1": ["从零开始。"],
        "2": ["跨分钟进位。"],
        "3": ["结束早于开始。"],
        "4": ["零时长。"],
        "5": ["乱序字幕。"],
        "6": ["超长时间戳。"],
    }

    assert main(["probe", str(src)]) == 0
    work = tmp_path / "_work"
    assert main(["align", str(src), "--out", str(work)]) == 0
    aligned = json.loads((work / "aligned.json").read_text(encoding="utf-8"))
    assert [r["time"] for r in aligned] == [t for _, t, _ in cues]

    rc, zh_path, bi_path = _assemble_and_verify(tmp_path, src, translations)
    assert rc == 0
    assert "全部通过" in capsys.readouterr().out

    _, _, zh_cues = read_srt(str(zh_path))
    _, _, bi_cues = read_srt(str(bi_path))
    assert [c["time"] for c in zh_cues] == [t for _, t, _ in cues]
    assert [c["time"] for c in bi_cues] == [t for _, t, _ in cues]


# ---------------------------------------------------------------- 2. 编码边界

@pytest.mark.parametrize("encoding, bom, expected_bom", [
    ("utf-8", False, False),
    ("utf-8", True, True),
    ("gbk", False, False),
    ("gb18030", False, False),
    ("utf-16", False, False),       # UTF-16 LE BOM on little-endian host
    ("utf-16-le", False, False),
    ("utf-16-be", False, False),
])
def test_read_srt_encodings(tmp_path, encoding, bom, expected_bom):
    sample = "1\r\n00:00:00,000 --> 00:00:02,000\r\n你好，世界。\r\n"
    if encoding == "utf-16-le":
        raw = b"\xff\xfe" + sample.encode("utf-16-le")
        p = tmp_path / f"sample_{encoding}.srt"
        p.write_bytes(raw)
    elif encoding == "utf-16-be":
        raw = b"\xfe\xff" + sample.encode("utf-16-be")
        p = tmp_path / f"sample_{encoding}.srt"
        p.write_bytes(raw)
    else:
        p = _write_raw(tmp_path / f"sample_{encoding}_{bom}.srt", sample, encoding=encoding, bom=bom)

    got_bom, got_crlf, cues = read_srt(str(p))
    assert got_bom is expected_bom
    assert got_crlf is True
    assert len(cues) == 1
    assert cues[0]["idx"] == "1"
    assert cues[0]["time"] == "00:00:00,000 --> 00:00:02,000"
    assert cues[0]["body"] == ["你好，世界。"]


def test_probe_gbk_chinese_reference(tmp_path, capsys):
    p = _write_raw(
        tmp_path / "ref_gbk.srt",
        "1\r\n00:00:00,000 --> 00:00:02,000\r\n这是参考中文字幕。\r\n",
        encoding="gbk",
    )
    assert main(["probe", str(p)]) == 0
    out = capsys.readouterr().out
    assert "含中文 True" in out


def test_read_srt_gb18030_rare_character(tmp_path):
    # “𠮷”/“镕” 在 GB18030 中合法但在 GBK 中不一定存在，验证回退能覆盖 GB18030
    p = _write_raw(
        tmp_path / "ref_gb18030.srt",
        "1\n00:00:00,000 --> 00:00:02,000\n镕𠮷测试。\n",
        encoding="gb18030",
    )
    bom, crlf, cues = read_srt(str(p))
    assert (bom, crlf) == (False, False)
    assert cues[0]["body"] == ["镕𠮷测试。"]


def test_read_srt_crlf_vs_lf_and_missing_final_newline(tmp_path):
    p_crlf = _write_raw(tmp_path / "crlf.srt", "1\r\n00:00:00,000 --> 00:00:01,000\r\nHello")
    p_lf = _write_raw(tmp_path / "lf.srt", "1\n00:00:00,000 --> 00:00:01,000\nHello")

    assert read_srt(str(p_crlf)) == (
        False, True, [{"idx": "1", "time": "00:00:00,000 --> 00:00:01,000", "body": ["Hello"]}]
    )
    assert read_srt(str(p_lf)) == (
        False, False, [{"idx": "1", "time": "00:00:00,000 --> 00:00:01,000", "body": ["Hello"]}]
    )


def test_verify_rejects_missing_bom_and_lf_only(tmp_path):
    src = _write_raw(tmp_path / "src.srt", "1\r\n00:00:00,000 --> 00:00:01,000\r\nHi.\r\n")
    zh_no_bom = _write_raw(tmp_path / "zh.srt", "1\r\n00:00:00,000 --> 00:00:01,000\r\n嗨。\r\n", bom=False)
    bi_lf = _write_raw(tmp_path / "bi.srt", "1\n00:00:00,000 --> 00:00:01,000\nHi.\n嗨。\n", bom=True)
    assert main(["verify", str(src), str(zh_no_bom), str(bi_lf)]) == 1


# ---------------------------------------------------------------- 3. 空字幕边界

@pytest.mark.parametrize("raw", [
    b"",
    b"\xef\xbb\xbf",
    b"   \n\t\r\n  ",
])
def test_empty_and_whitespace_only_files(tmp_path, capsys, raw):
    p = tmp_path / "empty.srt"
    p.write_bytes(raw)
    bom, _, cues = read_srt(str(p))
    assert cues == []
    assert bom is (raw == b"\xef\xbb\xbf")

    assert main(["probe", str(p)]) == 0
    assert "cue 数 0" in capsys.readouterr().out

    work = tmp_path / "_work"
    assert main(["align", str(p), "--out", str(work)]) == 0
    assert json.loads((work / "aligned.json").read_text(encoding="utf-8")) == []

    # 空文件经 assemble -> verify 不应触发 ZeroDivisionError
    rc, zh_path, bi_path = _assemble_and_verify(tmp_path, p, {})
    assert rc == 0
    assert zh_path.is_file() and bi_path.is_file()


def test_cue_with_empty_text_and_all_empty_translations(tmp_path, capsys):
    src = _write_raw(
        tmp_path / "empty_cue.srt",
        "1\r\n00:00:00,000 --> 00:00:02,000\r\n\r\n2\r\n00:00:02,000 --> 00:00:04,000\r\nHello.\r\n",
    )
    _, _, cues = read_srt(str(src))
    assert len(cues) == 2
    assert cues[0]["body"] == []
    assert cues[1]["body"] == ["Hello."]

    # 所有译文都为空字符串：verify 应返回 1 并提示空译文，不得 ZeroDivisionError
    rc, _, _ = _assemble_and_verify(tmp_path, src, {"1": [""], "2": ["   "]})
    assert rc == 1
    out = capsys.readouterr().out
    assert "空译文 2 条" in out


def test_blank_lines_between_and_within_cues(tmp_path):
    # 多空行以及含空格/制表符的空白分隔行都应正确分块
    between = (
        "1\r\n00:00:00,000 --> 00:00:01,000\r\nFirst.\r\n"
        "\r\n\r\n"
        "2\r\n00:00:01,000 --> 00:00:02,000\r\nSecond.\r\n"
        "   \t \r\n"
        "3\r\n00:00:02,000 --> 00:00:03,000\r\nThird.\r\n"
    )
    p_between = _write_raw(tmp_path / "between.srt", between)
    _, _, cues = read_srt(str(p_between))
    assert [c["idx"] for c in cues] == ["1", "2", "3"]
    assert [c["body"] for c in cues] == [["First."], ["Second."], ["Third."]]

    # SRT 规范下空行终止当前 cue，所以 cue 正文里的空行会拆出第二个块
    within = "1\n00:00:00,000 --> 00:00:02,000\nLine A\n\nLine B\n"
    p_within = _write_raw(tmp_path / "within.srt", within)
    _, _, split_cues = read_srt(str(p_within))
    assert len(split_cues) == 2
    assert split_cues[0]["body"] == ["Line A"]
    assert split_cues[1]["idx"] == "Line B"


def test_write_srt_empty_lines_round_trips(tmp_path):
    p = tmp_path / "empty_out.srt"
    write_srt(str(p), [])
    assert read_srt(str(p)) == (True, True, [])


# ---------------------------------------------------------------- 4. 重叠字幕边界

def test_overlapping_same_nested_and_adjacent_cues_preserved(tmp_path, capsys):
    cues = [
        ("1", "00:00:00,000 --> 00:00:04,000", "Overlapping A."),
        ("2", "00:00:02,000 --> 00:00:06,000", "Overlapping B."),
        ("3", "00:00:10,000 --> 00:00:13,000", "Same window A."),
        ("4", "00:00:10,000 --> 00:00:13,000", "Same window B."),
        ("5", "00:00:20,000 --> 00:00:30,000", "Outer nested cue."),
        ("6", "00:00:22,000 --> 00:00:24,000", "Inner nested cue."),
        ("7", "00:00:30,000 --> 00:00:32,000", "Adjacent cue."),
    ]
    text = "\r\n\r\n".join(f"{i}\r\n{t}\r\n{body}" for i, t, body in cues) + "\r\n"
    src = _write_raw(tmp_path / "overlap.srt", text)

    translations = {
        "1": ["重叠字幕甲。"],
        "2": ["重叠字幕乙。"],
        "3": ["同时间窗甲。"],
        "4": ["同时间窗乙。"],
        "5": ["外层嵌套字幕。"],
        "6": ["内层嵌套字幕。"],
        "7": ["首尾相接字幕。"],
    }

    assert main(["probe", str(src)]) == 0
    rc, zh_path, bi_path = _assemble_and_verify(tmp_path, src, translations)
    assert rc == 0
    assert "全部通过" in capsys.readouterr().out

    _, _, zh_cues = read_srt(str(zh_path))
    _, _, bi_cues = read_srt(str(bi_path))
    assert [(c["idx"], c["time"]) for c in zh_cues] == [(i, t) for i, t, _ in cues]
    assert [(c["idx"], c["time"]) for c in bi_cues] == [(i, t) for i, t, _ in cues]
    for (i, _, en), bi in zip(cues, bi_cues):
        assert bi["body"] == [en, *translations[i]]


# ---------------------------------------------------------------- 5. 离线演示脚本

def test_offline_demo_runs_cleanly(tmp_path):
    import os
    import subprocess
    import sys

    demo = Path(__file__).resolve().parents[1] / "examples" / "offline_demo.py"
    out_dir = tmp_path / "demo_out"
    r = subprocess.run(
        [sys.executable, str(demo), "--out", str(out_dir)],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "全部通过" in r.stdout.decode("utf-8", "replace")
    assert (out_dir / "demo.zh-CN.srt").is_file()
    assert (out_dir / "demo.zh-en.srt").is_file()
