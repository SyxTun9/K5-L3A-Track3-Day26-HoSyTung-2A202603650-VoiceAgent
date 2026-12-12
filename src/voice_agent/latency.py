"""Đo latency tự động theo từng lượt hội thoại (Bài nâng cao C).

Ghi nhận mốc thời gian giữa ``UserStoppedSpeakingFrame`` và ``BotStartedSpeakingFrame``
để tính độ trễ phản hồi (giây) cho từng lượt, lưu vào file transcript JSONL, và cung cấp
hàm thống kê (trung bình, p50, p90, min, max) cho lệnh ``voice-agent latency``.
"""

from __future__ import annotations

import glob
import math
import time
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencyStats:
    count: int
    mean_s: float
    p50_s: float
    p90_s: float
    min_s: float
    max_s: float
    files: int


class LatencyTracker:
    """Theo dõi thời điểm ngừng nói của người dùng và bắt đầu nói của bot (thuần Python)."""

    def __init__(self, transcript: TranscriptLogger):
        self._transcript = transcript
        self._user_stopped_at: float | None = None
        self._turn = 0

    def on_user_stopped_speaking(self, now: float | None = None) -> None:
        self._user_stopped_at = time.monotonic() if now is None else now

    def on_bot_started_speaking(self, now: float | None = None) -> float | None:
        if self._user_stopped_at is None:
            # Bỏ qua câu chào lúc khởi động hoặc frame lặp lại khi chưa có lượt user mới.
            return None
        current = time.monotonic() if now is None else now
        latency_s = round(max(0.0, current - self._user_stopped_at), 3)
        self._user_stopped_at = None
        self._turn += 1
        self._transcript.write(
            "latency",
            f"{latency_s:.3f}s",
            latency_s=latency_s,
            turn=self._turn,
        )
        return latency_s


def build_latency_observer(transcript: TranscriptLogger):
    """Tạo Pipecat BaseObserver đo latency giữa lúc user ngừng nói và bot bắt đầu nói."""
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class LatencyObserver(BaseObserver):
        def __init__(self, tracker: LatencyTracker):
            super().__init__()
            self.tracker = tracker
            self._seen_frame_ids: set[int] = set()

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            if not isinstance(frame, (UserStoppedSpeakingFrame, BotStartedSpeakingFrame)):
                return
            frame_id = getattr(frame, "id", None)
            if frame_id is not None:
                if frame_id in self._seen_frame_ids:
                    return
                self._seen_frame_ids.add(frame_id)
            elif not getattr(data, "first_push", True):
                return

            if isinstance(frame, UserStoppedSpeakingFrame):
                self.tracker.on_user_stopped_speaking()
            elif isinstance(frame, BotStartedSpeakingFrame):
                latency_s = self.tracker.on_bot_started_speaking()
                if latency_s is not None:
                    logger.info("Latency lượt {}: {:.3f}s", self.tracker._turn, latency_s)

    return LatencyObserver(LatencyTracker(transcript))


def expand_transcript_paths(patterns: list[str]) -> list[Path]:
    """Mở rộng danh sách đường dẫn / glob pattern (hỗ trợ cả Windows shell không tự expand)."""
    resolved: list[Path] = []
    seen: set[Path] = set()
    for raw in patterns:
        matches = sorted(glob.glob(raw))
        candidates = [Path(m) for m in matches] if matches else [Path(raw)]
        for path in candidates:
            if path.is_file() and path not in seen:
                seen.add(path)
                resolved.append(path)
    return resolved


def percentile(values: list[float], pct: float) -> float:
    """Tính phân vị (0..100) theo phép nội suy tuyến tính trên danh sách đã sắp xếp."""
    if not values:
        raise ValueError("Danh sách rỗng")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return ordered[lo]
    weight = rank - lo
    return ordered[lo] + (ordered[hi] - ordered[lo]) * weight


def compute_latency_stats(paths: list[Path]) -> LatencyStats | None:
    """Đọc các file transcript JSONL và tổng hợp thống kê latency."""
    values: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            raw = row.get("latency_s")
            if isinstance(raw, (int, float)):
                values.append(float(raw))
    if not values:
        return None
    return LatencyStats(
        count=len(values),
        mean_s=sum(values) / len(values),
        p50_s=percentile(values, 50),
        p90_s=percentile(values, 90),
        min_s=min(values),
        max_s=max(values),
        files=len(paths),
    )
