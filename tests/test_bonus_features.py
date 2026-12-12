"""Unit tests cho Bài nâng cao C (đo latency tự động) và Bài nâng cao D (xử lý im lặng)."""

from __future__ import annotations

import json

import pytest
from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
from pipecat.observers.base_observer import FramePushed
from pipecat.processors.frame_processor import FrameDirection

from voice_agent.cli import main as cli_main
from voice_agent.config import ConfigError, load_config
from voice_agent.idle import IdlePromptController
from voice_agent.latency import (
    expand_transcript_paths,
    extract_latencies,
    make_turn_latency_observer,
    summarize_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


# ---- Bài nâng cao C: Đo latency tự động ----
def test_summarize_latencies_computes_avg_p50_p90():
    summary = summarize_latencies([1.2, 0.8, 1.5, 2.4, 1.0, 1.1, 1.3, 1.4, 1.6, 3.0])
    assert summary is not None
    assert summary.count == 10
    assert summary.avg == pytest.approx(1.53)
    assert summary.p50 == pytest.approx(1.3)
    assert summary.p90 == pytest.approx(2.4)
    assert summary.min_secs == pytest.approx(0.8)
    assert summary.max_secs == pytest.approx(3.0)
    assert summarize_latencies([]) is None


async def test_turn_latency_observer_records_once_per_turn(tmp_path):
    now_mono = [100.0]
    now_wall = [1700000000.0]
    transcript = TranscriptLogger("sess1", log_dir=tmp_path)
    observer = make_turn_latency_observer(
        transcript,
        monotonic_fn=lambda: now_mono[0],
        wall_fn=lambda: now_wall[0],
    )

    def push(frame):
        return FramePushed(
            source=None,
            destination=None,
            frame=frame,
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )

    # Bot chào lúc mới kết nối (chưa có user nói) -> không ghi latency.
    await observer.on_push_frame(push(BotStartedSpeakingFrame()))
    assert not transcript.path.exists()

    # Lượt 1: cùng frame đi qua nhiều processor trong pipeline chỉ tính 1 lần.
    stop_frame = UserStoppedSpeakingFrame()
    await observer.on_push_frame(push(stop_frame))
    now_mono[0] = 100.5
    await observer.on_push_frame(push(stop_frame))  # duplicate frame id -> phải bỏ qua!

    now_mono[0] = 101.45
    now_wall[0] = 1700000001.45
    bot_frame = BotStartedSpeakingFrame()
    await observer.on_push_frame(push(bot_frame))
    await observer.on_push_frame(push(bot_frame))  # duplicate -> bỏ qua

    rows = read_transcript(transcript.path)
    assert len(rows) == 1
    assert rows[0]["event"] == "turn_latency"
    assert rows[0]["turn"] == 1
    assert rows[0]["latency_secs"] == pytest.approx(1.45)


def test_cli_latency_reads_glob_and_prints_summary(tmp_path, capsys):
    f1 = tmp_path / "transcript-a.jsonl"
    f2 = tmp_path / "transcript-b.jsonl"
    f1.write_text(
        "\n".join(
            [
                json.dumps({"role": "user", "text": "Học phí bao nhiêu?"}),
                json.dumps({"role": "metric", "event": "turn_latency", "latency_secs": 1.2}),
                json.dumps({"role": "metric", "event": "turn_latency", "latency_secs": 1.8}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    f2.write_text(
        json.dumps({"role": "metric", "event": "turn_latency", "latency_secs": 2.4}) + "\n",
        encoding="utf-8",
    )
    pattern = str(tmp_path / "transcript-*.jsonl")
    assert len(expand_transcript_paths([pattern])) == 2
    assert extract_latencies(expand_transcript_paths([pattern])) == [1.2, 1.8, 2.4]

    rc = cli_main(["latency", pattern])
    out = capsys.readouterr().out
    assert rc == 0
    assert "3 lượt" in out
    assert "1.800s" in out
    assert "p90" in out


# ---- Bài nâng cao D: Xử lý im lặng & kết thúc hội thoại ----
def test_idle_controller_prompts_once_then_ends():
    ctrl = IdlePromptController("Trợ lý Chan", language="vi")

    text1, end1 = ctrl.on_idle()
    assert end1 is False
    assert "câu hỏi" in text1.lower()

    # Người dùng nói lại -> reset bộ đếm im lặng.
    ctrl.on_user_activity()
    text2, end2 = ctrl.on_idle()
    assert end2 is False

    # Im lặng lần 2 liên tiếp -> chào tạm biệt và kết thúc.
    text3, end3 = ctrl.on_idle()
    assert end3 is True
    assert "Trợ lý Chan" in text3


def test_idle_timeout_config_validation(base_env):
    cfg = load_config({**base_env, "IDLE_TIMEOUT_SECS": "20"})
    cfg.validate()
    assert cfg.idle_timeout_secs == 20.0
    assert cfg.summary()["idle timeout"] == "20.0s"

    cfg_off = load_config({**base_env, "IDLE_TIMEOUT_SECS": "0"})
    cfg_off.validate()
    assert cfg_off.summary()["idle timeout"] == "off"

    with pytest.raises(ConfigError, match="IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "IDLE_TIMEOUT_SECS": "-5"}).validate()
    with pytest.raises(ConfigError, match="IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "IDLE_TIMEOUT_SECS": "500"}).validate()
