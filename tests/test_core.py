"""纯函数单元测试：解析 / 规范化 / 对齐。"""
import pytest
from conftest import ENGLISH, REF_BILINGUAL
from conftest import write_srt as make_srt

from srt_cn_translate.srt_tools import (
    align_map, norm_en, read_srt, split_bilingual, t2ms, write_srt,
)


def test_read_srt_parses_cues(tmp_path):
    p = make_srt(tmp_path / "a.srt", ENGLISH, bom=True)
    bom, crlf, cues = read_srt(str(p))
    assert (bom, crlf) == (True, True)
    assert [c["idx"] for c in cues] == ["1", "2", "3", "4"]
    assert cues[2]["body"] == ["[GRUNTS]", "Like the bomb, or like Jesus H."]
    assert cues[0]["time"] == "00:00:00,000 --> 00:00:03,000"


def test_read_srt_lf_without_bom(tmp_path):
    p = make_srt(tmp_path / "lf.srt", ENGLISH, bom=False, eol="\n")
    bom, crlf, cues = read_srt(str(p))
    assert (bom, crlf) == (False, False)
    assert len(cues) == 4


def test_read_srt_missing_file_exits_with_message():
    with pytest.raises(SystemExit) as ei:
        read_srt("no_such_file.srt")
    assert "文件不存在" in str(ei.value)


def test_write_srt_uses_bom_and_crlf(tmp_path):
    p = tmp_path / "out.srt"
    write_srt(str(p), ["1", "00:00:00,000 --> 00:00:03,000", "你好，世界。"])
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert b"\n" not in raw.replace(b"\r\n", b"")


def test_norm_en_strips_speaker_and_sound_effects():
    assert norm_en(["-MICK: The grease is not the problem."]) == "the grease is not the problem"
    assert norm_en(["[GRUNTS]", "Like the bomb, or like Jesus H."]) == "like the bomb or like jesus h"


def test_norm_en_drops_cjk_and_punctuation():
    assert norm_en(["Orange Delta 安保", "118 万"]) == "orange delta 118"


def test_split_bilingual_by_cjk():
    zh, en = split_bilingual(["比赛马上就要开始了。", "The game's gonna be startin' soon."])
    assert zh == ["比赛马上就要开始了。"]
    assert en == ["The game's gonna be startin' soon."]


def test_t2ms():
    assert t2ms("00:01:02,500") == 62500
    assert t2ms("") is None
    assert t2ms("abc") is None


def test_align_map_identical_tracks():
    ours = [norm_en(lines) for _, _, lines in ENGLISH]
    ref = [norm_en(lines[1:]) for _, _, lines in REF_BILINGUAL]     # 去掉首行中文
    m = align_map(ours, ref)
    assert sorted(m) == [0, 1, 2, 3]
    assert sorted(m.values()) == [0, 1, 2, 3]


def test_align_map_absorbs_leading_cue_in_reference():
    # 参考轨比目标轨多一条片头 cue：后面的 cue 应整体错位对上
    ours = ["alpha beta gamma", "delta epsilon zeta"]
    ref = ["intro line", "alpha beta gamma", "delta epsilon zeta"]
    assert align_map(ours, ref) == {0: 1, 1: 2}


def test_align_map_ignores_crossing_blocks():
    # difflib 只认不交叉的公共块：两条 cue 顺序对调时只匹配其中一块，不会张冠李戴
    ours = ["alpha beta gamma", "delta epsilon zeta"]
    ref = ["delta epsilon zeta", "alpha beta gamma"]
    assert align_map(ours, ref) == {1: 0}
