"""测试夹具：用内存数据生成 .srt 文件，不依赖任何外部样本。"""
import json

import pytest

CRLF = "\r\n"


def timecode(i, seconds_each=3):
    """第 i 条 cue 的时间码（从 0 起），形如 00:00:03,000 --> 00:00:06,000"""
    def tc(sec):
        h, rem = divmod(sec, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d},000"
    return f"{tc(i * seconds_each)} --> {tc((i + 1) * seconds_each)}"


# 4 条英文 cue（目标轨）：覆盖说话人前缀、方括号音效、中英混排
ENGLISH = [
    ("1", timecode(0), ["The game's gonna be startin' soon."]),
    ("2", timecode(1), ["-MICK: The grease is not the problem."]),
    ("3", timecode(2), ["[GRUNTS]", "Like the bomb, or like Jesus H."]),
    ("4", timecode(3), ["Orange Delta 安保", "118 万"]),
]

# 对应的中文译文：全角标点、每 cue ≤2 行、标记行原样保留
CHINESE = {
    "1": ["比赛马上就要开始了。"],
    "2": ["-MICK: 问题不在油上。"],
    "3": ["[GRUNTS]", "就是炸弹的炸，或者耶稣的稣。"],
    "4": ["Orange Delta 安保", "118 万"],
}

# 参考双语字幕：每个 cue = [中文行, *英文行]（用于 align 的 --ref-bilingual）
REF_BILINGUAL = [
    (idx, t, [CHINESE[idx][-1], *lines])
    for idx, t, lines in ENGLISH
]


def srt_text(cues, eol=CRLF):
    """cues: [(idx, time, [line, ...]), ...] → SRT 文本（cue 之间以空行分隔）"""
    blocks = [eol.join([str(idx), time, *lines]) for idx, time, lines in cues]
    return (eol * 2).join(blocks) + eol


def write_srt(path, cues, bom=False, eol=CRLF):
    data = srt_text(cues, eol=eol).encode("utf-8")
    if bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)
    return path


def write_zh_json(zh_dir, chinese):
    """按 align 产出的约定写译文 JSON：{"cue编号": ["行1", "行2"]}"""
    zh_dir.mkdir(parents=True, exist_ok=True)
    (zh_dir / "batch_01.json").write_text(
        json.dumps(chinese, ensure_ascii=False), encoding="utf-8")
    return zh_dir


@pytest.fixture
def target_srt(tmp_path):
    """目标英文轨"""
    return write_srt(tmp_path / "target.[eng].srt", ENGLISH)


@pytest.fixture
def ref_srt(tmp_path):
    """参考双语字幕"""
    return write_srt(tmp_path / "ref_bilingual.srt", REF_BILINGUAL)


@pytest.fixture
def zh_dir(tmp_path):
    """译文 JSON 目录（内容 = CHINESE）"""
    return write_zh_json(tmp_path / "_work" / "zh", CHINESE)
