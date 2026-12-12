"""Đo độ trễ phản hồi tự động (Bài nâng cao C).

- ``TurnLatencyObserver``: Pipecat observer ghi thời điểm ``UserStoppedSpeakingFrame`` và
  ``BotStartedSpeakingFrame`` cho từng lượt, tính latency (giây) và ghi vào transcript JSONL.
- ``extract_latencies`` & ``summarize_latencies``: thuần Python để tính trung bình, p50, p90
  và phục vụ lệnh ``voice-agent latency logs/transcript-*.jsonl``.
"""

from __future__ import annotations

import glob
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencySummary:
    count: int
    avg: float
    p50: float
    p90: float
    min_secs: float
    max_secs: float


def percentile(sorted_values: list[float], p: float) -> float:
    """Nearest-rank percentile trên danh sách đã sắp xếp tăng dần (p trong (0, 100])."""
    if not sorted_values:
        raise ValueError("Danh sách rỗng")
    rank = max(1, math.ceil((p / 100.0) * len(sorted_values)))
    return sorted_values[min(len(sorted_values) - 1, rank - 1)]


def summarize_latencies(values: Iterable[float]) -> LatencySummary | None:
    cleaned = sorted(float(v) for v in values if v is not None and v >= 0)
    if not cleaned:
        return None
    return LatencySummary(
        count=len(cleaned),
        avg=sum(cleaned) / len(cleaned),
        p50=percentile(cleaned, 50),
        p90=percentile(cleaned, 90),
        min_secs=cleaned[0],
        max_secs=cleaned[-1],
    )


def expand_transcript_paths(patterns: Iterable[str | Path]) -> list[Path]:
    """Mở rộng glob pattern (cần thiết trên Windows PowerShell vì shell không tự expand ``*``)."""
    paths: list[Path] = []
    seen: set[Path] = set()
    for item in patterns:
        raw = str(item)
        matched = sorted(glob.glob(raw)) if any(ch in raw for ch in "*?[]") else [raw]
        for m in matched:
            p = Path(m)
            if p.is_file() and p not in seen:
                seen.add(p)
                paths.append(p)
    return paths


def extract_latencies(paths: Iterable[Path]) -> list[float]:
    values: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            val = row.get("latency_secs")
            if isinstance(val, (int, float)) and val >= 0:
                values.append(float(val))
    return values


def make_turn_latency_observer(
    transcript: TranscriptLogger,
    *,
    monotonic_fn: Callable[[], float] = time.monotonic,
    wall_fn: Callable[[], float] = time.time,
):
    """Tạo Pipecat BaseObserver theo dõi UserStoppedSpeakingFrame → BotStartedSpeakingFrame."""
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnLatencyObserver(BaseObserver):
        def __init__(self) -> None:
            super().__init__()
            self._seen_frames: set[int] = set()
            self._user_stopped_mono: float | None = None
            self._user_stopped_wall: float | None = None
            self._turn_index: int = 0

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if frame.id in self._seen_frames:
                return
            self._seen_frames.add(frame.id)
            # Giữ kích thước bộ nhớ ổn định cho phiên dài.
            if len(self._seen_frames) > 4096:
                self._seen_frames.clear()

            if isinstance(frame, UserStoppedSpeakingFrame):
                self._user_stopped_mono = monotonic_fn()
                self._user_stopped_wall = round(wall_fn(), 3)
            elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_mono is not None:
                now_mono = monotonic_fn()
                now_wall = round(wall_fn(), 3)
                latency_secs = round(max(0.0, now_mono - self._user_stopped_mono), 3)
                stopped_wall = self._user_stopped_wall
                self._user_stopped_mono = None
                self._user_stopped_wall = None
                self._turn_index += 1
                logger.info(
                    "Turn #{} latency (UserStopped → BotStarted): {:.3f}s",
                    self._turn_index,
                    latency_secs,
                )
                transcript.write_event(
                    "turn_latency",
                    turn=self._turn_index,
                    user_stopped_ts=stopped_wall,
                    bot_started_ts=now_wall,
                    latency_secs=latency_secs,
                )

    return TurnLatencyObserver()
