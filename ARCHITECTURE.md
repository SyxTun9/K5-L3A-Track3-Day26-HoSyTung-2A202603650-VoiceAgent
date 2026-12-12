# Voice Agent Architecture Record — Trợ lý Học vụ

Tài liệu kiến trúc cho Voice Agent hỏi đáp quy chế học vụ & hỗ trợ sinh viên. Không ghi API key. `voice-agent submission-check` fail nếu còn chữ `TODO`.

## 1. System overview

**Domain:** Quy chế Học vụ & Hỗ trợ Sinh viên (Phòng Đào tạo).
**Người dùng mục tiêu:** Sinh viên cần hỏi đáp nhanh bằng giọng nói về đăng ký tín chỉ, điểm số, thi cử, học bổng, bảo lưu, thực tập, khóa luận và các thủ tục sinh viên.
**Phạm vi trả lời:** 18 chủ đề quy chế học vụ trong `knowledge/faq.md` (giờ làm việc Phòng Đào tạo, tín chỉ, rút môn, cách tính điểm, điểm qua môn, học lại/cải thiện, cấm thi, hoãn thi, phúc khảo, học bổng, bảo lưu, chuyển ngành/song ngành, chuẩn ngoại ngữ, thực tập/khóa luận, cảnh báo học vụ, cấp bảng điểm/giấy xác nhận, làm lại thẻ sinh viên, đóng và miễn giảm học phí).
**Ngoài phạm vi:** Giá cả thị trường, thời tiết, căn tin, ký túc xá hoặc câu hỏi không có trong tài liệu → agent từ chối lịch sự và gợi ý hỏi về các chủ đề học vụ.

```mermaid
flowchart LR
    U(["🧑 Sinh viên"]) -->|giọng nói| T1["WebRTC"]
    T1 --> VAD["Silero VAD<br/>stop 0.2s · conf 0.7"]
    VAD --> STT["Groq Whisper STT<br/>whisper-large-v3-turbo · vi"]
    STT --> LLM["Groq LLM<br/>openai/gpt-oss-20b · temp 0.3"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>18 mục")]
    LLM --> TTS["Cartesia TTS<br/>sonic-3 · vi"]
    TTS --> T2["WebRTC"] -->|giọng nói| U
    LLM -.-> LOG[("📝 logs/transcript-*.jsonl")]
    OBS["⏱️ LatencyObserver<br/>(Bài nâng cao C)"] -.->|"ghi latency_s"| LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,LLM,TTS,OBS ai
    class KB,LOG data
```

**Tính năng nâng cao đã triển khai (Bài C — Đo latency tự động):**
- Thêm `LatencyTracker` và `LatencyObserver` (`src/voice_agent/latency.py`), đăng ký vào `PipelineWorker(..., observers=[build_latency_observer(transcript)])` trong `src/voice_agent/bot.py`.
- Tự động đo khoảng thời gian từ `UserStoppedSpeakingFrame` đến `BotStartedSpeakingFrame` cho từng lượt (bỏ qua câu chào ban đầu và chống ghi trùng frame khi đi qua nhiều processor), lưu trường `latency_s` vào `logs/transcript-*.jsonl`.
- Thêm lệnh CLI `voice-agent latency logs/transcript-*.jsonl` in ra số lượt đo, trung bình (mean), trung vị (p50), phân vị 90 (p90), min và max.
- Bổ sung hỗ trợ `STT_BASE_URL` trong `config.py` và `services.py` để dùng chung endpoint tương thích OpenAI của Groq cho cả LLM và Whisper STT.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Groq (`STT_PROVIDER=openai`, `STT_BASE_URL=https://api.groq.com/openai/v1`) `whisper-large-v3-turbo` | `AGENT_LANGUAGE=vi` | Tốc độ nhận dạng nhanh (~0.32–0.73s/câu), hỗ trợ tiếng Việt tốt và dùng chung 1 Groq API key |
| LLM | Groq (`LLM_PROVIDER=openai`, `LLM_BASE_URL=https://api.groq.com/openai/v1`) `openai/gpt-oss-20b` | `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=500` | Phản hồi nhanh nhất trong nhóm ổn định (live mean 1.402s), gọi tool `search_knowledge` chính xác 100%, không bị lỗi schema như `qwen3.8-27b`; cần `max_tokens=500` vì là reasoning model |
| TTS | Cartesia `sonic-3` | `TTS_VOICE=a0e99841-438c-4a64-b679-ae501e7d6091`, `AGENT_LANGUAGE=vi` | Hỗ trợ streaming WebSocket độ trễ thấp (TTFB ~0.1–0.2s), phát âm tiếng Việt rõ ràng |
| VAD / turn-taking | Silero VAD + Local Smart Turn v3.2 | `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true` | Chạy local bằng ONNX, kết hợp Smart Turn v3 giảm cắt lời, hỗ trợ ngắt lời (barge-in) ngay lập tức |
| Knowledge base | 18 mục trong `knowledge/faq.md` (Quy chế Học vụ) | `KB_TOP_K=3`, `KB_MIN_SCORE=0.2` | Tìm kiếm unigram + bigram tiếng Việt bỏ dấu có trọng số IDF, đạt 100% (22/22) trên `eval/questions.json` |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Câu hỏi từ STT"] --> C{"Chào hỏi /<br/>cảm ơn?"}
    C -->|có| R1["Trả lời tự nhiên<br/>không gọi tool"]
    C -->|không| S["search_knowledge(query)"]
    S --> F{"found?"}
    F -->|true| R2["Trả lời tối đa 3 câu ngắn<br/>chỉ dựa trên results"]
    F -->|false| R3["Từ chối lịch sự + gợi ý<br/>hỏi về học vụ"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **System prompt (`src/voice_agent/prompts.py`):** bắt buộc trả lời tiếng Việt, tối đa 3 câu ngắn, cấm markdown/emoji/gạch đầu dòng để TTS đọc tự nhiên; bắt buộc gọi tool `search_knowledge` cho mọi câu hỏi kiến thức và chỉ dùng thông tin tool trả về.
- **Xử lý `found=false`:** tool trả về `{"found": False, "results": []}` khi không có mục nào đạt `KB_MIN_SCORE`, không cung cấp dữ liệu để LLM suy diễn; prompt yêu cầu nói *"Xin lỗi, mình chưa có thông tin này trong tài liệu."* và gợi ý chủ đề học vụ khác.
- **An toàn log và bí mật:** `logs/transcript-*.jsonl` chỉ lưu timestamp, `session`, `role`, `text` và `latency_s`; không lưu audio, không lưu API key. File `.env` và `logs/*` được loại trừ trong `.gitignore` và kiểm tra tự động bởi `tests/test_release_safety.py`.

## 4. Thí nghiệm tuning

Đo thực tế qua 2 nguồn:
1. **Phiên live qua micro (`logs/transcript-1864ad7f.jsonl`)** đo tự động bằng `LatencyObserver` + lệnh `voice-agent latency logs/transcript-*.jsonl`: **6 lượt — mean 1.402s, p50 1.567s, p90 1.744s, min 0.816s, max 1.765s**.
2. **Benchmark so sánh 4 cấu hình trên cùng bộ 6 câu hỏi** (5 câu học vụ + 1 câu ngoài phạm vi, chạy thật qua Groq Whisper STT + Groq LLM + `search_knowledge` + cộng `VAD_STOP_SECS` và ~0.15s TTFB Cartesia).

| # | Thay đổi so với baseline | Latency TB (s) | Bị cắt lời / lỗi | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| 0 | Baseline (`openai/gpt-oss-20b`, `VAD_STOP_SECS=0.2`, `temp=0.3`, `max_tokens=500`, `KB_TOP_K=3`) | 2.01 (live: 1.40) | 0 | 6/6 | Nhanh nhất, gọi tool chuẩn 100%; ở phiên live có `mean=1.402s`, `p90=1.744s` |
| 1 | `VAD_STOP_SECS=0.6`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2` (`gpt-oss-20b`) | 5.40 *(2.57 khi không throttle)* | 0 | 6/6 | Câu trả lời bám sát tài liệu, ngắn hơn; khi gọi liên tục gặp rate-limit backoff của Groq Free Tier ở 4 câu giữa |
| 2 | Đổi `LLM_MODEL=openai/gpt-oss-120b` (`VAD=0.6`, `temp=0.2`, `KB_TOP_K=2`) | 2.78 | 0 | 6/6 | Chất lượng diễn đạt tự nhiên nhất, gọi tool 100% chính xác, chậm hơn #0 khoảng 0.77s |
| 3 | Đổi `LLM_MODEL=qwen/qwen3.8-27b` (`VAD=0.6`, `temp=0.2`, `KB_TOP_K=2`) | 1.99 *(4 câu chạy được)* | 2 lỗi HTTP 400 | 2/6 | Bị hallucinate tên tool (`search_khanh` không tồn tại) ở 2/6 câu và tự bịa câu #13 không gọi tool → loại |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#5e35b1"}}}}%%
xychart-beta
    title "Latency trung bình (s) theo cấu hình"
    x-axis ["#0 Live (mic)", "#0 Benchmark", "#2 gpt-oss-120b", "#3 qwen3.8 (2 lỗi)"]
    y-axis "giây" 0 --> 3.5
    bar [1.40, 2.01, 2.78, 1.99]
```

**Kết luận cấu hình chốt và trade-off:** Chốt **cấu hình #0 (`openai/gpt-oss-20b`, `VAD_STOP_SECS=0.2`, `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=500`, `KB_TOP_K=3`)**. So với `gpt-oss-120b` (#2), `gpt-oss-20b` đạt cùng độ chính xác 6/6 nhưng nhanh hơn ~0.77s (live mean 1.402s, p90 1.744s). Loại `qwen/qwen3.8-27b` (#3) dù nhanh vì không ổn định khi gọi function calling (hallucinate tên tool và bỏ qua tool). Với `openai/gpt-oss-20b`, cần giữ `LLM_MAX_TOKENS=500` vì đây là reasoning model (nếu giảm xuống 150 sẽ hết token trước khi sinh `tool_calls`).

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý hỏi chủ đề học vụ khác | ✅ Offline 4/4; Live (`Giá vàng hôm nay...`) từ chối đúng; Benchmark 4/4 |
| STT nghe sai / câu mơ hồ | Hỏi lại ngắn gọn hoặc từ chối an toàn nếu không khớp KB | ✅ Live lượt 1: STT nghe *"tiến trị"* thay vì *"tín chỉ"* → trả `found=false`, từ chối không bịa |
| Người dùng ngắt lời | Bot dừng nói ngay lập tức và lắng nghe câu hỏi mới (`ALLOW_INTERRUPTIONS=true`) | ✅ Live lượt 4 (`interrupted: true` trong `logs/transcript-1864ad7f.jsonl`) và video demo |
| Provider lỗi 401/429/timeout | `voice-agent check --online` kiểm tra key trước khi chạy; log rõ mã lỗi 404/429 | ✅ Đã gặp và kiểm chứng thực tế HTTP 429 (OpenAI hết credit) và HTTP 404 (model không tồn tại) |
| Người dùng im lặng lâu | Bot giữ yên lặng, không tự phát tiếng | ✅ Kiểm tra khi kết nối chờ trước khi nói trong phiên live |

## 6. Reproducibility

- **Môi trường:** Windows 11, Python 3.13.15, `pipecat-ai` 1.18.0, `pytest` 8.4.2, `ruff` 0.17.7, Microsoft Edge (WebRTC client), mạng Wi-Fi/4G cá nhân tại Việt Nam.
- **Cài đặt & kiểm thử offline:**
  ```powershell
  py -3 -m venv .venv
  .\.venv\Scripts\Activate.ps1
  python -m pip install -e ".[dev]"
  ruff check .
  pytest -q
  voice-agent eval
  ```
- **Chạy agent & đo latency tự động (Bài nâng cao C):**
  ```powershell
  voice-agent check --online
  voice-agent run
  # Sau phiên chạy:
  voice-agent latency logs/transcript-*.jsonl
  ```
- **Cấu hình chốt (`.env`):** `LLM_PROVIDER=openai`, `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_MODEL=openai/gpt-oss-20b`, `LLM_TEMPERATURE=0.3`, `LLM_MAX_TOKENS=500`, `STT_PROVIDER=openai`, `STT_BASE_URL=https://api.groq.com/openai/v1`, `STT_MODEL=whisper-large-v3-turbo`, `TTS_PROVIDER=cartesia`, `TTS_MODEL=sonic-3`, `VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `ALLOW_INTERRUPTIONS=true`.
