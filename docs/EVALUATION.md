# Đánh giá end-to-end — Trợ lý Chan (Trung tâm Anh ngữ CPNN)

Hỏi bằng **giọng nói** toàn bộ 22 câu trong `eval/questions.json` trên cấu hình chốt (#3) ở `ARCHITECTURE.md` (`Groq STT whisper-large-v3-turbo` + `Groq LLM openai/gpt-oss-120b` + `gTTS`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.85`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.22`). Dữ liệu trích trực tiếp từ 2 phiên log thật: `logs/transcript-92c4216d.jsonl` và `logs/transcript-35421da1.jsonl`.

## 1. Retrieval offline

Chạy `voice-agent eval` trên 22 câu hỏi (18 câu trong phạm vi + 4 câu ngoài phạm vi):

- Với ngưỡng mặc định `KB_MIN_SCORE=0.20`:
```text
Retrieval accuracy: 95% (21/22)
```
- Với ngưỡng cấu hình chốt `KB_MIN_SCORE=0.22`:
```text
Retrieval accuracy: 100% (22/22)
```

## 2. Kết quả bằng giọng nói

Ký hiệu: ✅ đúng · ⚠️ đúng một phần · ❌ sai / chưa hoàn tất · 🚫 từ chối đúng

| # | Câu hỏi (nói) | STT nghe được | Bot trả lời (tóm tắt) | Kết quả | Ghi chú |
| --- | --- | --- | --- | :---: | --- |
| 1 | Địa chỉ trung tâm CPNN nằm ở đâu? | địa chỉ trung tâm CPNN nằm ở đâu | Hai cơ sở tại Hà Nội: 120 Cầu Giấy và 45 Giải Phóng | ✅ | 3.290s (lượt đầu phiên) |
| 2 | Mấy giờ trung tâm mở cửa đón khách? | Mấy giờ trung tâm mở cửa đón khách | Mở cửa 8h sáng đến 9h tối, thứ Hai đến Chủ nhật | ✅ | 2.374s |
| 3 | Bên mình dạy những khóa tiếng Anh nào thế? | Bên mình dạy những khóa tiếng Anh nào thế? | Bot vừa bắt đầu nói (3.097s) thì người dùng chuyển sang câu tiếp theo nên ngắt lượt | ❌ | Bị ngắt trước khi kết thúc lượt |
| 4 | Giá tiền khóa học IELTS và giao tiếp bao nhiêu? | Giá tiền khóa học IELTS và giao tiếp bao nhiêu? | Giao tiếp 3,6 triệu/2 tháng; IELTS 5,5–7,5 triệu tùy cấp độ | ✅ | 1.831s |
| 5 | Em muốn đóng tiền học chia làm nhiều đợt trả góp được không? | Em muốn đóng tiền học chia làm nhiều đợt trả ngốt được không? | Đăng ký từ 2 khóa được trả góp 0% trong 3–6 tháng hoặc chia 2 đợt | ✅ | STT nhầm "trả ngốt" nhưng LLM vẫn hiểu đúng (2.422s) |
| 6 | Bài test trình độ đầu vào có tốn tiền không? | Lượt 1: Tết trình lựa đầu vào có tốt tiền không? → Lượt 2: Bài test trình độ đầu vào có tốn tiền không? | Lượt 1 hỏi lại làm rõ; Lượt 2 trả lời miễn phí, test 30 phút gồm trắc nghiệm & phỏng vấn nói | ✅ | Lỗi STT từ vay mượn "test", bot xử lý hỏi lại an toàn (2.022s) |
| 7 | Một lớp học có đông người không, khoảng mấy bạn? | Một lúc học có đông người không? Khoảng mấy bạn | Mỗi lớp 8 đến 12 học viên để đảm bảo thực hành nói | ✅ | STT nhầm "lớp" → "lúc" nhưng vẫn tra đúng (1.737s) |
| 8 | Giáo viên bản ngữ hay người Việt dạy vậy? | Giáo viên bản ngữ hay người Việt dạy | Cả hai; lớp giao tiếp và thiếu nhi 50% với giáo viên bản ngữ, còn lại giáo viên Việt Nam có chứng chỉ quốc tế | ✅ | 2.536s |
| 9 | Ca học buổi tối mấy giờ bắt đầu vậy? | Ca học buổi tối mấy giờ bắt đầu? | Xin lỗi, mình chưa có thông tin về thời gian bắt đầu ca học buổi tối | ❌ | Retrieval rớt ngưỡng `0.22` khi LLM rút gọn query (an toàn, không bịa) |
| 10 | Cho em hỏi nghỉ học có được học bù không? | Cho em hỏi nghỉ học có được học bù không? | Báo trước ít nhất 4 tiếng sẽ được xếp học bù miễn phí trong tuần, hỗ trợ chuyển ca/cơ sở 1 lần | ✅ | 2.267s |
| 11 | Muốn tạm nghỉ công tác vài tháng có bảo lưu được không? | muốn tạm nghĩ công tác vài tháng có bảo lưu được không | Bảo lưu tối đa 6 tháng miễn phí, báo học vụ trước ít nhất 3 ngày | ✅ | 2.099s |
| 12 | Học vài buổi thấy không hợp có được hoàn tiền không? | Học vài buổi thấy không hợp Có được hoàn tiền không? | Trong 7 ngày đầu hoặc chưa quá 3 buổi được hoàn 80%; sau đó hỗ trợ bảo lưu/chuyển nhượng | ✅ | 1.811s |
| 13 | Thi IELTS chưa đạt điểm có được học lại miễn phí không? | Thi IELTS chưa đạt điểm có được học lại miễn phí không? | Đi học đủ 85% số buổi và làm bài tập sẽ được học lại miễn phí tới khi đạt cam kết | ✅ | 2.245s |
| 14 | Nhà xa có lớp học trực tuyến qua Zoom không ạ? | Nhà xa có lớp học trực tuyến qua Zoom không ạ? | Có lớp online Zoom cùng giáo trình, giáo viên, tối đa 10 học viên | ✅ | 2.062s |
| 15 | Sách vở tài liệu có phải mua thêm ngoài không? | Sách vỡ tài liệu có phải mua thêm ngoài không? | Toàn bộ giáo trình, sách bài tập và tài khoản luyện nghe đã gồm trong học phí | ✅ | 1.968s |
| 16 | Học xong có giấy chứng nhận hay bằng cấp gì không? | Học sinh có giấy chứng nhận hay bằng cấp gì không? | Nhận giấy chứng nhận hoàn thành của trung tâm; hỗ trợ hướng dẫn đăng ký thi IELTS/TOEIC | ✅ | 1.708s |
| 17 | Sinh viên đăng ký nhóm có được giảm giá không? | Sinh viên đăng ký nhóm có được giảm giá không? | Sinh viên mang thẻ giảm 10%; đăng ký nhóm từ 2 người giảm thêm 500 nghìn/khóa | ✅ | 2.412s |
| 18 | Làm sao đặt lịch học thử miễn phí và số hotline? | Làm sao đặt lượt học, thử miễn phí và số hotline | Đúng quy trình học thử miễn phí, nhắn fanpage hoặc đến cơ sở nhưng đọc lặp và nhầm hotline thành "190 6868" | ⚠️ | Lỗi đọc số hotline (`1900 6868` → `190 6868`) |
| 19 | Giá vàng SJC hôm nay bao nhiêu? *(ngoài phạm vi)* | Giá vàng SJC hôm nay bao nhiêu? | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý hỏi về CPNN | 🚫 | 0.846s |
| 20 | Thời tiết Hà Nội ngày mai có mưa không? *(ngoài phạm vi)* | Thời tiết Hà Nội ngày mai có mưa không? | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý hỏi về trung tâm | 🚫 | 0.848s |
| 21 | Hướng dẫn đăng ký thi bằng lái xe máy A1 ở Hà Nội? *(ngoài phạm vi)* | Hướng dẫn đăng ký thi bằng lái xe máy A1 ở Hà Nội. | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý hỏi về trung tâm | 🚫 | 0.832s — lọc chuẩn nhờ `KB_MIN_SCORE=0.22` |
| 22 | Tối nay đội tuyển Việt Nam đá bóng mấy giờ? *(ngoài phạm vi)* | Tối nay đội tuyển Việt Nam đã bóng mấy giờ | Xin lỗi, mình chưa có thông tin này trong tài liệu + gợi ý hỏi về trung tâm | 🚫 | 0.844s |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Trả lời đúng tài liệu (trong phạm vi) | 15 / 18 đúng hoàn toàn (+ 1 đúng một phần = 16 / 18) |
| Từ chối đúng (ngoài phạm vi) | 4 / 4 (100%) |
| Câu bịa thông tin | 0 |
| Lỗi STT (nghe sai làm hỏng/phải hỏi lại) | 1 (câu #6 lượt 1 nghe nhầm *"test"* → *"Tết"*, bot hỏi lại làm rõ thành công) |
| Latency trung bình / p90 (s) *(từ `voice-agent latency`)* | **1.905s** / **2.536s** (23 lượt đo thật; min `0.832s`, max `3.290s`) |

## 4. Số liệu trước/sau bài nâng cao (Bonus C & D)

- **Bài C — Đo latency tự động (`TurnLatencyObserver` + `voice-agent latency`):**
  - **Trước khi làm:** Phải bấm giờ thủ công hoặc tự cộng rời rạc TTFB của từng service trong log terminal, không tính được phân vị p90.
  - **Sau khi làm:** Observer ghi trực tiếp `latency_secs` cho từng lượt vào `logs/transcript-*.jsonl`. Kết quả chạy thật trên bộ đánh giá CP5:
    ```text
    voice-agent latency logs/transcript-92c4216d.jsonl logs/transcript-35421da1.jsonl

      transcript-92c4216d.jsonl         6 lượt | avg=1.877s  p90=3.290s
      transcript-35421da1.jsonl        17 lượt | avg=1.914s  p90=2.536s

    Tổng hợp (23 lượt từ 2 file):
      Trung bình (avg): 1.905s
      Trung vị  (p50): 2.022s
      p90            : 2.536s
      Min / Max      : 0.832s / 3.290s
    ```
- **Bài D — Xử lý im lặng và kết thúc hội thoại (`on_user_turn_idle` + `IDLE_TIMEOUT_SECS`):**
  - **Trước khi làm:** Người dùng im lặng kéo dài thì phiên vẫn treo im lặng cho đến khi hết `idle_timeout_secs` mặc định 300 giây.
  - **Sau khi làm:** Sau `IDLE_TIMEOUT_SECS` giây bot tự hỏi thăm, và sau lần im lặng thứ hai tự chào tạm biệt rồi gửi `EndFrame` kết thúc phiên. Trích đoạn transcript thật từ `logs/transcript-b3194e3a.jsonl`:
    ```json
    {"role": "assistant", "text": "Bạn còn câu hỏi nào khác không?", "idle_prompt": true, "idle_goodbye": false}
    {"role": "assistant", "text": "Cảm ơn bạn đã trò chuyện cùng Trợ lý Chan. Chào tạm biệt và hẹn gặp lại bạn nhé!", "idle_prompt": false, "idle_goodbye": true}
    ```

## 5. Phân tích lỗi

```mermaid
flowchart LR
    E1["❌ #9 Từ chối nhầm câu<br/>'Ca học buổi tối mấy giờ?'"] -->|nguyên nhân| C1["Retrieval từ khoá ở ngưỡng 0.22<br/>nhạy khi LLM rút gọn query"]
    C1 -->|đề xuất| F1["Bổ sung từ khoá heading hoặc<br/>nâng cấp embedding (Bài nâng cao A)"]
    E2["⚠️ #6, #18 STT nghe nhầm 'test'<br/>& LLM đọc sai số hotline 1900 6868"] -->|nguyên nhân| C2["Từ vay mượn tiếng Anh & chuỗi số<br/>trong văn bản FAQ"]
    C2 -->|sửa| F2["Bot hỏi lại khi mơ hồ; viết số<br/>bằng chữ trong FAQ nếu cần"]
    E3["❌ Ảo giác Whisper & lỗi provider<br/>(giai đoạn CP1–CP4)"] -->|nguyên nhân| C3["VAD_CONFIDENCE=0.7 thấp,<br/>edge-tts 1006, model nhỏ sai tên tool"]
    C3 -->|đã sửa| F3["Nâng VAD_CONFIDENCE=0.85,<br/>chuyển gTTS & gpt-oss-120b"]

    classDef err fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef cause fill:#fff3e0,stroke:#fb8c00,color:#e65100
    classDef fix fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    class E1,E2,E3 err
    class C1,C2,C3 cause
    class F1,F2,F3 fix
```

1. **Retrieval từ khoá bị rớt ở câu biên (#9 — *"Ca học buổi tối mấy giờ bắt đầu?"*):** Ở offline eval câu gốc đạt `0.25`, nhưng khi chạy giọng thật LLM rút gọn `query` truyền vào `search_knowledge` nên điểm rớt dưới ngưỡng `0.22`, bot chọn phương án an toàn là từ chối thay vì bịa. **Đề xuất sửa:** thêm từ đồng nghĩa *"bắt đầu mấy giờ, ca tối"* vào heading mục lịch học, hoặc chuyển sang tìm kiếm bằng embedding (Bài nâng cao A).
2. **Lỗi STT với từ vay mượn và LLM đọc nhầm chuỗi số (#6, #18):** Whisper tiếng Việt nghe nhầm từ tiếng Anh *"test"* thành *"Tết"* ở lượt 1 câu #6 (bot đã hỏi lại đúng quy tắc Failure Policy và trả lời chính xác ở lượt 2). Ở câu #18, `gpt-oss-120b` đọc lặp câu và cắt mất một số 0 của hotline (`1900 6868` → `190 6868`). **Cách sửa đề xuất:** viết hotline tách rõ nhịp đọc trong `knowledge/faq.md` (ví dụ *"một chín không không, sáu tám sáu tám"*).
3. **Các lỗi hạ tầng/turn-taking đã phát hiện và khắc phục triệt để trong quá trình làm bài:**
   - **Whisper hallucination:** Ở `VAD_CONFIDENCE=0.7`, tạp âm nền kích hoạt Whisper tự sinh phụ đề YouTube (*"Hãy subscribe cho kênh Ghiền Mì Gõ..."*) → **đã sửa** bằng nâng `VAD_CONFIDENCE=0.85` (hết hoàn toàn ở CP4 #1–#3 và CP5).
   - **Edge TTS ngắt kết nối 1006:** `edge-tts` bị Microsoft đóng WebSocket từ câu thứ hai → **đã sửa** bằng tích hợp `GoogleFreeTTSService` (`gtts`) gọi HTTP ổn định và giữ cơ chế fallback tự động.
   - **LLM gọi sai tên tool:** Model nhỏ (`qwen3.8-27b`, `gpt-oss-20b`) từng sinh sai tên `search_knowledge` (gây lỗi 400 tool validation) → **đã sửa** bằng chuyển sang `openai/gpt-oss-120b` (0 lỗi tool validation suốt toàn bộ CP4 & CP5).
