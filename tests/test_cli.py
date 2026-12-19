"""端到端：probe → align → assemble → verify，经 main(argv) 驱动。"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import CHINESE, write_zh_json

from srt_cn_translate import __version__
from srt_cn_translate.srt_tools import main

REPO_ROOT = Path(__file__).resolve().parents[1]
UTF8_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}


# ---------------------------------------------------------------- probe

def test_probe_reports_cues(target_srt, capsys):
    assert main(["probe", str(target_srt)]) == 0
    out = capsys.readouterr().out
    assert "cue 数 4" in out
    assert "BOM False" in out and "CRLF True" in out


def test_probe_missing_file_does_not_crash(tmp_path, capsys):
    assert main(["probe", str(tmp_path / "nope.srt")]) == 0
    assert "!! 不存在" in capsys.readouterr().out


# ---------------------------------------------------------------- align

def test_align_writes_batches_into_batches_dir(target_srt, ref_srt, tmp_path, capsys):
    out = tmp_path / "_work"
    main(["align", str(target_srt), "--ref-bilingual", str(ref_srt), "--out", str(out)])
    # 回归：旧版把工作稿直接写在 _work/ 下，与 README / SKILL.md 约定的 _work/batches/ 不一致
    assert (out / "batches" / "batch_01.txt").is_file()
    assert not (out / "batch_01.txt").exists()
    assert (out / "aligned.json").is_file()
    assert "-> 命中" in capsys.readouterr().out
    res = json.loads((out / "aligned.json").read_text(encoding="utf-8"))
    assert len(res) == 4 and all(r["cands"] for r in res)      # 4 条全部有参考译文


def test_align_hint_follows_out_dir(target_srt, ref_srt, tmp_path, capsys):
    main(["align", str(target_srt), "--ref-bilingual", str(ref_srt), "--out", str(tmp_path / "w")])
    out = capsys.readouterr().out
    assert "w/batches/batch_XX.txt" in out and "w/zh/batch_XX.json" in out
    assert "_work" not in out                                   # 提示不再写死 _work


# ---------------------------------------------------------------- assemble + verify

def _assemble(tmp_path, target_srt, chinese):
    zh_dir = write_zh_json(tmp_path / "zh", chinese)
    base = tmp_path / "out"
    main(["assemble", str(target_srt), "--zh", str(zh_dir), "--base", str(base)])
    return Path(str(base) + ".zh-CN.srt"), Path(str(base) + ".zh-en.srt")


def test_assemble_then_verify_passes(target_srt, zh_dir, tmp_path, capsys):
    base = tmp_path / "out" / "nested" / "片名"        # 目录尚不存在 → 应自动创建
    main(["assemble", str(target_srt), "--zh", str(zh_dir), "--base", str(base)])
    zh, bi = Path(str(base) + ".zh-CN.srt"), Path(str(base) + ".zh-en.srt")
    assert zh.is_file() and bi.is_file()
    assert zh.read_bytes().startswith(b"\xef\xbb\xbf")

    assert main(["verify", str(target_srt), str(zh), str(bi)]) == 0
    assert "全部通过" in capsys.readouterr().out


@pytest.mark.parametrize("bad, hint", [
    ({"1": ["比赛马上就要开始了."]}, "半角标点"),                       # 半角句号
    ({"3": ["[GRUNTS]", "就是炸弹的炸，", "或者耶稣的稣。"]}, "最大行数"),   # 每 cue 最多 2 行
    ({"1": [""]}, "空译文"),
])
def test_verify_rejects_non_compliant_output(target_srt, tmp_path, capsys, bad, hint):
    zh, bi = _assemble(tmp_path, target_srt, {**CHINESE, **bad})
    assert main(["verify", str(target_srt), str(zh), str(bi)]) == 1
    assert hint in capsys.readouterr().out


def test_verify_rejects_edited_bilingual_track(target_srt, zh_dir, tmp_path):
    base = tmp_path / "out"
    main(["assemble", str(target_srt), "--zh", str(zh_dir), "--base", str(base)])
    bi = Path(str(base) + ".zh-en.srt")
    # 双语轨必须严格等于「英文原文行 + 中文行」：手改一行就应当被查出
    bi.write_bytes(bi.read_bytes().replace("比赛马上就要开始了。".encode(), "手改的译文。".encode()))
    assert main(["verify", str(target_srt), str(base) + ".zh-CN.srt", str(bi)]) == 1


def test_assemble_refuses_missing_translation(target_srt, tmp_path):
    zh_dir = write_zh_json(tmp_path / "zh", {k: v for k, v in CHINESE.items() if k != "4"})
    with pytest.raises(SystemExit) as ei:
        main(["assemble", str(target_srt), "--zh", str(zh_dir), "--base", str(tmp_path / "o")])
    assert "缺失 1 条" in str(ei.value)
    assert not (tmp_path / "o.zh-CN.srt").exists()      # 缺译文时不得写出半成品


def test_assemble_refuses_missing_zh_dir(target_srt, tmp_path):
    with pytest.raises(SystemExit) as ei:
        main(["assemble", str(target_srt), "--zh", str(tmp_path / "nope"),
              "--base", str(tmp_path / "o")])
    assert "译文目录不存在" in str(ei.value)


# ---------------------------------------------------------------- 命令行入口

def test_version_flag(capsys):
    with pytest.raises(SystemExit) as ei:
        main(["--version"])
    assert ei.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_version_matches_pyproject():
    text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version = "([^"]+)"', text, re.MULTILINE)
    assert m and m.group(1) == __version__


def test_python_m_entry_point(target_srt):
    r = subprocess.run([sys.executable, "-m", "srt_cn_translate", "probe", str(target_srt)],
                       capture_output=True, env=UTF8_ENV, check=False)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "cue 数 4" in r.stdout.decode("utf-8")


def test_verify_does_not_crash_under_gbk_pipe(target_srt, zh_dir, tmp_path):
    # 回归：输出被管道捕获且编码为 GBK 时，结果行里的 ✅ 会触发 UnicodeEncodeError
    base = tmp_path / "out"
    main(["assemble", str(target_srt), "--zh", str(zh_dir), "--base", str(base)])
    r = subprocess.run(
        [sys.executable, "-m", "srt_cn_translate", "verify", str(target_srt),
         str(base) + ".zh-CN.srt", str(base) + ".zh-en.srt"],
        capture_output=True, env={**os.environ, "PYTHONIOENCODING": "gbk"}, check=False,
    )
    assert r.returncode == 0, r.stderr.decode("gbk", "replace")
    assert b"UnicodeEncodeError" not in r.stderr


def test_help_does_not_crash_under_non_utf8_console():
    """回归：英文 Windows（cp1252）上，含中文的帮助与参数报错曾可能 UnicodeEncodeError。"""
    for args in (["--help"], ["no-such-command"]):
        r = subprocess.run([sys.executable, "-m", "srt_cn_translate", *args],
                           capture_output=True,
                           env={**os.environ, "PYTHONIOENCODING": "cp1252"}, check=False)
        assert b"UnicodeEncodeError" not in r.stderr, args
    assert subprocess.run([sys.executable, "-m", "srt_cn_translate", "--help"],
                          capture_output=True,
                          env={**os.environ, "PYTHONIOENCODING": "cp1252"}, check=False
                          ).returncode == 0


def test_scripts_launcher_keeps_zero_install_usage(target_srt):
    r = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "srt_tools.py"), "probe", str(target_srt)],
        capture_output=True, env=UTF8_ENV, cwd=str(REPO_ROOT), check=False,
    )
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    assert "cue 数 4" in r.stdout.decode("utf-8")
