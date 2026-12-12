"""Unit tests cho Bài nâng cao C: LatencyTracker, LatencyObserver và CLI latency."""

from __future__ import annotations

import pytest

from voice_agent.cli import main
from voice_agent.latency import (
    LatencyTracker,
    build_latency_observer,
    compute_latency_stats,
    expand_transcript_paths,
    percentile,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def test_latency_tracker_records_turn_and_ignores_greeting(tmp_path):
    log = TranscriptLogger("sess1", log_dir=tmp_path)
    tracker = LatencyTracker(log)

    # Câu chào lúc mới kết nối (chưa có lượt user) phải bị bỏ qua.
    assert tracker.on_bot_started_speaking(now=10.0) is None

    # Lượt 1: user ngừng nói lúc 20.0s, bot bắt đầu nói lúc 21.45s.
    tracker.on_user_stopped_speaking(now=20.0)
    assert tracker.on_bot_started_speaking(now=21.45) == pytest.approx(1.45)

    # BotStartedSpeakingFrame lặp lại khi chưa có lượt user mới phải bị bỏ qua.
    assert tracker.on_bot_started_speaking(now=22.0) is None

    # Lượt 2: user ngừng nói lúc 30.0s, bot nói lúc 31.2s.
    tracker.on_user_stopped_speaking(now=30.0)
    assert tracker.on_bot_started_speaking(now=31.2) == pytest.approx(1.2)

    rows = read_transcript(log.path)
    assert len(rows) == 2
    assert rows[0]["role"] == "latency" and rows[0]["turn"] == 1
    assert rows[0]["latency_s"] == pytest.approx(1.45)
    assert rows[1]["turn"] == 2 and rows[1]["latency_s"] == pytest.approx(1.2)


def test_percentile_and_compute_latency_stats(tmp_path):
    log1 = TranscriptLogger("s1", log_dir=tmp_path)
    log2 = TranscriptLogger("s2", log_dir=tmp_path)

    log1.write("user", "xin chào")
    for idx, val in enumerate([1.0, 1.5, 2.0], start=1):
        log1.write("latency", f"{val:.3f}s", latency_s=val, turn=idx)
    for idx, val in enumerate([2.5, 3.0], start=1):
        log2.write("latency", f"{val:.3f}s", latency_s=val, turn=idx)

    paths = expand_transcript_paths([str(tmp_path / "transcript-*.jsonl")])
    assert len(paths) == 2

    stats = compute_latency_stats(paths)
    assert stats is not None
    assert stats.count == 5
    assert stats.files == 2
    assert stats.mean_s == pytest.approx(2.0)
    assert stats.p50_s == pytest.approx(2.0)
    assert stats.p90_s == pytest.approx(2.8)
    assert stats.min_s == pytest.approx(1.0)
    assert stats.max_s == pytest.approx(3.0)
    assert percentile([1.8], 90) == pytest.approx(1.8)


async def test_latency_observer_deduplicates_frames(tmp_path):
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
    from pipecat.observers.base_observer import FramePushed
    from pipecat.processors.frame_processor import FrameDirection

    log = TranscriptLogger("obs1", log_dir=tmp_path)
    observer = build_latency_observer(log)

    user_stop = UserStoppedSpeakingFrame()
    bot_start = BotStartedSpeakingFrame()

    # Cùng một frame đi qua nhiều processor trong pipeline chỉ được xử lý 1 lần.
    for first_push in (True, False):
        await observer.on_push_frame(
            FramePushed(
                source=None,  # type: ignore[arg-type]
                destination=None,  # type: ignore[arg-type]
                frame=user_stop,
                direction=FrameDirection.DOWNSTREAM,
                timestamp=1,
                first_push=first_push,
            )
        )
    for first_push in (True, False):
        await observer.on_push_frame(
            FramePushed(
                source=None,  # type: ignore[arg-type]
                destination=None,  # type: ignore[arg-type]
                frame=bot_start,
                direction=FrameDirection.DOWNSTREAM,
                timestamp=2,
                first_push=first_push,
            )
        )

    rows = read_transcript(log.path)
    assert len(rows) == 1
    assert rows[0]["role"] == "latency"
    assert rows[0]["latency_s"] >= 0.0


def test_cli_latency_prints_mean_and_p90(tmp_path, capsys):
    log = TranscriptLogger("cli1", log_dir=tmp_path)
    log.write("latency", "1.200s", latency_s=1.2, turn=1)
    log.write("latency", "2.400s", latency_s=2.4, turn=2)

    code = main(["latency", str(tmp_path / "transcript-*.jsonl")])
    out = capsys.readouterr().out
    assert code == 0
    assert "1.800s" in out
    assert "p90" in out


def test_cli_latency_returns_error_when_missing(tmp_path):
    assert main(["latency", str(tmp_path / "nonexistent-*.jsonl")]) == 1
