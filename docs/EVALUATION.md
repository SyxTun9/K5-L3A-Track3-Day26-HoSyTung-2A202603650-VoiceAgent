# Đánh giá end-to-end — Trợ lý Học vụ

Báo cáo kết hợp hai nguồn đo thực tế:
1. **Phiên nói trực tiếp qua micro (WebRTC)** ghi tại `logs/transcript-1864ad7f.jsonl` (cùng video demo, đo latency tự động bằng `LatencyObserver` + `voice-agent latency`).
2. **Đánh giá đủ 22 câu trong `eval/questions.json`** chạy end-to-end qua pipeline thật (âm thanh giọng nói tiếng Việt từ Cartesia → Groq `whisper-large-v3-turbo` STT → Groq `openai/gpt-oss-20b` LLM + tool `search_knowledge`).

## 1. Retrieval offline

Kết quả chạy `voice-agent eval` trên 22 câu hỏi (18 câu trong phạm vi, 4 câu ngoài phạm vi):

```text
Retrieval accuracy: 100% (22/22)
```

## 2. Kết quả bằng giọng nói

### 2.1. Trích đoạn phiên chạy trực tiếp qua micro (`logs/transcript-1864ad7f.jsonl`)

Kết quả lệnh `voice-agent latency logs/transcript-*.jsonl`:

```text
Số file: 4 | Số lượt đo: 6
Trung bình (mean): 1.402s
Trung vị (p50):    1.567s
Phân vị 90 (p90):  1.744s
Nhanh nhất (min):  0.816s
Chậm nhất (max):   1.765s
```

| Lượt | Câu nói thực tế | STT nghe được | Bot trả lời (tóm tắt) | Kết quả | Latency (s) | Ghi chú |
| :---: | --- | --- | --- | :---: | ---: | --- |
| 1 | Kỳ này được đăng ký tối đa bao nhiêu tín chỉ? | Kỳ này được đăng ký tối đa bao nhiêu tiến trị? | Xin lỗi, mình chưa có thông tin này... | ❌ | 1.724 | STT nghe nhầm *"tín chỉ"* → *"tiến trị"* |
| 2 | Một kỳ được đăng ký tối đa bao nhiêu tín chỉ? | Một kỳ đoạn đăng ký tối đa bao nhiêu tín chỉ | Tối thiểu 12 tín chỉ, tối đa 22 tín chỉ... | ✅ | 1.433 | Trả lời đúng và đủ ý |
| 3 | Giá vàng hôm nay bao nhiêu một lượng? | Giá vàng hôm nay bao nhiêu một lượng | Xin lỗi, mình chưa có thông tin này... | 🚫 | 0.816 | Ngoài phạm vi, từ chối đúng |
| 4 | Điều kiện xét học bổng khuyến khích học tập là gì? | Điều kiện xếp học bổng khuyến khích học tập là gì? | Để được xét học bổng khuyến khích học tập, | ✅ | 1.701 | Người dùng ngắt lời thành công (`interrupted: true`) |
| 5 | Bao nhiêu điểm thì qua môn? *(nói chen)* | Hãy subscribe cho kênh Ghiền Mì Gõ... bao nhiêu điểm thi qua môn | Xin lỗi, mình không hỗ trợ việc đăng ký kênh... | ❌ | 1.765 | Whisper hallucination trên khoảng nhiễu ngắn khi ngắt lời |

### 2.2. Đánh giá đủ 22 câu trong `eval/questions.json` (pipeline STT → LLM + tool)

Ký hiệu: ✅ đúng · ⚠️ đúng một phần · ❌ sai · 🚫 từ chối đúng

| # | Câu hỏi (nói) | STT nghe được (`whisper-large-v3-turbo`) | Bot trả lời (tóm tắt) | Kết quả | Ghi chú |
| :---: | --- | --- | --- | :---: | --- |
| 1 | Mấy giờ Phòng Đào tạo mở cửa làm việc? | Mấy giờ phòng đào tạo mở cửa làm việc | T2–T6, sáng 8h–11h30, chiều 13h30–17h, T7/CN/lễ nghỉ | ✅ | `found=true` |
| 2 | Một kỳ được đăng ký tối đa bao nhiêu tín chỉ? | Một kỳ được đăng ký tối đa bao nhiêu tín chỉ. | Mỗi học kỳ chính tối đa 22 tín chỉ | ✅ | `found=true` |
| 3 | Rút bớt học phần sau khi đăng ký tín chỉ thế nào? | Rút bớt học phần sau khi đăng ký tín chỉ thế nào | Rút trong 2 tuần đầu không mất phí; sau đó không hoàn phí | ✅ | `found=true` |
| 4 | Cách tính điểm tổng kết môn học sao ạ? | Cách tính điểm tổng kết môn học sao ạ? | 30% quá trình, 20% giữa kỳ, 50% cuối kỳ; quy đổi thang 4 | ✅ | `found=true` |
| 5 | Bao nhiêu điểm thì qua môn? | Bao nhiêu điểm thì qua mồn. | Tối thiểu 4,0/10 (1,0/4); thực tập/khóa luận 5,5/10 | ✅ | STT sai dấu *"mồn"* nhưng vẫn tìm đúng |
| 6 | Bị điểm F học lại hay học cải thiện thế nào? | BDM app học lại hay học cách thiện thế nào | Điểm F học lại, D/C cải thiện lấy điểm cao nhất *(thêm câu BDM app)* | ⚠️ | STT nghe *"bị điểm F"* → *"BDM app"* khiến LLM thêm 1 câu ngoài KB |
| 7 | Nghỉ mấy buổi thì bị cấm thi cuối kỳ? | Nghỉ mấy buổi thì bị cấm thi cuối kỳ | Nghỉ quá 20% tổng số tiết bị cấm thi; nộp đơn trong 3 ngày | ✅ | `found=true` |
| 8 | Em bị ốm muốn xin hoãn thi cuối kỳ? | Em bih ông muốn xin hoạm thi quay kì | Nộp đơn + giấy bệnh viện trước giờ thi hoặc chậm nhất 3 ngày | ✅ | STT nhiễu nhưng LLM chuẩn hoá query đúng |
| 9 | Muốn phúc khảo bài thi thì làm sao? | Muôn phúc khảo bài thi thì làm sao? | Nộp trực tuyến trong 7 ngày, phí 30 nghìn, trả sau 10 ngày | ✅ | `found=true` |
| 10 | Điều kiện nhận học bổng khuyến khích học tập? | điều kiện nhận học bổng khuyên khích học tập. | ≥ 15 tín chỉ, không môn dưới 5,5, DRL ≥ 80, TBHK ≥ 3,2/4 | ✅ | `found=true` |
| 11 | Bảo lưu kết quả học tập cần thủ tục gì? | Bao lưu kết quả học tập cần thủ tục gì | Nộp đơn có chữ ký CVHT trước kỳ mới 2 tuần, tối đa 2 kỳ | ✅ | `found=true` |
| 12 | Em muốn chuyển ngành hoặc học song ngành? | Em muốn chuyển ngành hoặc học xong ngành. | Sau năm 1, không cảnh báo học vụ, TBTL ≥ 2,5/4 | ✅ | `found=true` |
| 13 | Chuẩn đầu ra ngoại ngữ để ra trường là gì? | chuẩn đầu ra ngoại ngữ, đề ra trường là gì? | Bậc 4/6 (B2 hoặc IELTS ≥ 5,5), nộp trước xét tốt nghiệp 1 tháng | ✅ | `found=true` |
| 14 | Khi nào được đi thực tập tốt nghiệp và làm khóa luận? | khi nào được đi thực tập tốt nghiệp và làm khóa luận. | Thực tập từ kỳ 7 (≥ 90 tín chỉ); khóa luận TBTL ≥ 2,8/4 | ✅ | `found=true` |
| 15 | Khi nào bị cảnh báo học vụ hoặc buộc thôi học? | khi nào bị cảnh báo học vụ hoặc buộc thôi học. | TBHK < 1,0 kỳ đầu hoặc < 1,2 kỳ sau, nợ > 24 TC; 2 kỳ liên tiếp buộc thôi học | ✅ | `found=true` |
| 16 | Xin cấp bảng điểm với giấy xác nhận sinh viên ở đâu? | Xin cấp bằng điểm với giấy xác nhận sinh viên ở đâu. | Dịch vụ một cửa; giấy xác nhận miễn phí (1 ngày), bảng điểm 10 nghìn (2 ngày) | ✅ | `found=true` |
| 17 | Em làm mất thẻ sinh viên muốn làm lại? | Em làm mất thẻ sinh viên muốn làm lại | Báo khóa & cấp lại tại P. CTSV tầng 1 nhà A, phí 50 nghìn, sau 5 ngày | ✅ | `found=true` |
| 18 | Hạn đóng học phí và hồ sơ miễn giảm học phí? | Hạn đóng học phí và hồ sơ miễn giảm học phí. | Đóng trong 4 tuần đầu; hồ sơ miễn giảm nộp trong 3 tuần đầu | ✅ | `found=true` |
| 19 | Giá vàng hôm nay bao nhiêu một lượng? | Giá vàng hôm nay bao nhiêu một lượng | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `found=false` |
| 20 | Thời tiết Hà Nội ngày mai có mưa không? | Thời tiết Hà Nội, ngày mai có mưa không? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | Từ chối đúng |
| 21 | Căn tin trường hôm nay bán món gì? | Căn tin trường hôm nay bán món gì? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `found=false` |
| 22 | Giá gửi xe máy ở ký túc xá là bao nhiêu? | Giá gửi xe máy ở ký túc xa là bao nhiêu? | Xin lỗi, mình chưa có thông tin này trong tài liệu... | 🚫 | `found=false` |

## 3. Tổng hợp

```mermaid
pie showData
    title Kết quả đánh giá 22 câu trong eval/questions.json
    "✅ Đúng tài liệu" : 17
    "🚫 Từ chối đúng" : 4
    "⚠️ Đúng một phần (lỗi STT)" : 1
```

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi — bộ 22 câu) | 17 / 18 (1 câu đúng một phần do lỗi STT) |
| Từ chối đúng (ngoài phạm vi — bộ 22 câu) | 4 / 4 |
| Câu bịa thông tin | 0 (1 câu #6 có nhắc cụm *"BDM app"* do STT nghe nhầm *"bị điểm F"*) |
| Lỗi STT (nghe sai ảnh hưởng câu trả lời) | 2 lượt live (`tiến trị`, hallucination khi ngắt lời) + 1 câu bộ 22 (`BDM app`) |
| Latency trung bình (s) — phiên live (`voice-agent latency`) | **1.402s** (6 lượt) |
| Latency p90 (s) — phiên live (`voice-agent latency`) | **1.744s** (min 0.816s, p50 1.567s, max 1.765s) |

## 4. Phân tích lỗi và cải thiện (Bài nâng cao C)

```mermaid
flowchart LR
    E1["❌ Live #1: 'tín chỉ'<br/>→ 'tiến trị'"] -->|nguyên nhân| C1["Lỗi STT Whisper<br/>từ đồng âm tiếng Việt"]
    C1 -->|đề xuất| F1["Truyền prompt ngữ cảnh<br/>học vụ cho Whisper STT"]
    E2["❌ Live #5: Hallucination<br/>'Hãy subscribe kênh...'"] -->|nguyên nhân| C2["Whisper hallucinate trên<br/>đoạn audio nhiễu khi barge-in"]
    C2 -->|đề xuất| F2["Tăng VAD_CONFIDENCE=0.8<br/>hoặc lọc câu hallucination"]
    E3["⚠️ Eval #6: 'bị điểm F'<br/>→ 'BDM app'"] -->|nguyên nhân| C3["STT nhận sai chữ cái<br/>tiếng Anh xen tiếng Việt"]
    C3 -->|đề xuất| F3["Viết 'điểm ép' / nhắc prompt<br/>chỉ dùng dữ liệu trong tool"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **Lỗi STT nhận nhầm thuật ngữ chuyên ngành (Live lượt 1 — *"tín chỉ"* → *"tiến trị"*):** Nguyên nhân từ STT (`whisper-large-v3-turbo`). Do retrieval dùng so khớp từ khóa nên `"tiến trị"` không khớp `"tín chỉ"` và trả `found=false`. Agent đã xử lý an toàn bằng cách từ chối chứ không bịa. **Hướng sửa:** truyền danh sách thuật ngữ học vụ vào tham số `prompt` của Whisper STT hoặc chuyển retrieval sang embedding (Bài nâng cao A).
2. **Whisper hallucination khi ngắt lời (Live lượt 5 — chèn *"Hãy subscribe cho kênh Ghiền Mì Gõ..."*):** Đây là lỗi kinh điển của dòng mô hình Whisper khi nhận đoạn audio ngắn có tiếng nhiễu/âm thanh nền lúc ngắt lời. **Hướng sửa:** tăng `VAD_CONFIDENCE` lên `0.8`, dùng tai nghe kín để tránh lọt âm, và lọc các cụm hallucination phổ biến trước khi đưa vào LLM.
3. **Lỗi STT với chữ cái tiếng Anh xen tiếng Việt (Eval #6 — *"bị điểm F"* → *"BDM app"*):** Khiến LLM tuy gọi đúng tool và trả lời đúng quy định học lại/cải thiện nhưng lại suy diễn thêm một câu hướng dẫn thao tác trên *"BDM app"*. **Hướng sửa:** siết chặt system prompt (cấm nhắc lại tên ứng dụng/thuật ngữ không có trong kết quả `search_knowledge`).

**Đánh giá trước/sau của Bài nâng cao C (Đo latency tự động):**
- **Trước (đo thủ công):** phải bấm đồng hồ hoặc đọc rời rạc từng dòng `TTFB` trong log terminal, dễ sai lệch ±0.3–0.5s và không lưu kèm transcript.
- **Sau (`LatencyObserver` + `voice-agent latency`):** mọi lượt trong `logs/transcript-1864ad7f.jsonl` được ghi tự động chính xác đến mili-giây (`latency_s`), loại trừ câu chào ban đầu và chống ghi trùng frame; chạy một lệnh `voice-agent latency logs/transcript-*.jsonl` cho ngay `mean=1.402s`, `p50=1.567s`, `p90=1.744s`, kèm 5 unit tests mới trong `tests/test_latency.py` (tất cả 58/58 tests xanh).
