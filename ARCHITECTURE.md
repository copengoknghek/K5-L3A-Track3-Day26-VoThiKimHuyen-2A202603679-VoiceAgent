# Voice Agent Architecture Record — Trợ lý Chan (Trung tâm Anh ngữ CPNN)

Tài liệu mô tả kiến trúc, cấu hình, thử nghiệm tuning và các tính năng nâng cao cho Voice Agent hỏi đáp của **Trung tâm Anh ngữ CPNN**.

## 1. System overview

- **Domain:** Tư vấn và hỏi đáp thông tin cho **Trung tâm Anh ngữ CPNN** (Trợ lý ảo **Chan**).
- **Người dùng mục tiêu:** Học viên mới, phụ huynh và sinh viên cần hỏi nhanh bằng giọng nói về khóa học, học phí, lịch học, kiểm tra đầu vào và chính sách trung tâm.
- **Phạm vi trả lời:** 18 nhóm thông tin trong `knowledge/faq.md` (địa chỉ 2 cơ sở, giờ mở cửa, 4 nhóm khóa học Giao tiếp / IELTS / TOEIC / Thiếu nhi, học phí, trả góp, test đầu vào, sĩ số, giáo viên, khung giờ học, học bù/chuyển lớp, bảo lưu, hoàn học phí, cam kết đầu ra, học online Zoom, giáo trình, chứng chỉ, ưu đãi sinh viên/nhóm, đăng ký học thử & hotline).
- **Ngoài phạm vi:** Mọi câu hỏi không nằm trong tài liệu CPNN (giá vàng, thời tiết, thi bằng lái xe, bóng đá…) phải từ chối lịch sự và gợi ý quay lại chủ đề khóa học tiếng Anh.

```mermaid
flowchart LR
    U(["🧑 Học viên"]) -->|giọng nói| T1["SmallWebRTC"]
    T1 --> VAD["Silero VAD<br/>stop 0.8s · conf 0.85"]
    VAD --> STT["Groq STT<br/>whisper-large-v3-turbo · vi"]
    STT --> UA["User Aggregator<br/>+ Idle Handler (Bonus D)"]
    UA --> LLM["Groq LLM<br/>openai/gpt-oss-120b · temp 0.2"]
    LLM <-->|search_knowledge| KB[("📚 knowledge/faq.md<br/>18 mục · top_k=2 · min=0.22")]
    LLM --> TTS["Google Free TTS (gTTS)<br/>PCM 24kHz · chunk 100ms"]
    TTS --> T2["SmallWebRTC"] -->|giọng nói| U
    UA -.->|UserStopped → BotStarted| OBS["TurnLatencyObserver<br/>(Bonus C)"]
    OBS -.-> LOG[("📝 logs/transcript-*.jsonl")]
    UA -.-> LOG
    LLM -.-> LOG

    classDef io fill:#e3f2fd,stroke:#1e88e5,color:#0d47a1
    classDef ai fill:#ede7f6,stroke:#5e35b1,color:#311b92
    classDef data fill:#fff8e1,stroke:#f9a825,color:#5d4037
    class T1,T2 io
    class VAD,STT,UA,LLM,TTS,OBS ai
    class KB,LOG data
```

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | Groq `whisper-large-v3-turbo` | `AGENT_LANGUAGE=vi` | Nhận dạng tiếng Việt nhanh, dùng chung 1 API key miễn phí với LLM, không bị lỗi 401/rate limit như gói free khác |
| LLM | Groq `openai/gpt-oss-120b` | `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `reasoning_effort=low` | Gọi tool `search_knowledge` chính xác (bản `20b` và `qwen3.8-27b` từng viết nhầm tên tool), `max_tokens=150` giúp câu trả lời ngắn gọn, giảm latency tổng |
| TTS | Google Free TTS (`gtts`) (`src/voice_agent/edge_tts.py`) | `TTS_PROVIDER=gtts`, PCM 24kHz mono, chunk 100ms | Miễn phí 100%, gọi HTTP ổn định (~0.25s/câu), tránh lỗi ngắt WebSocket 1006 của `edge-tts`; chia chunk 100ms giúp ngắt lời tức thì |
| VAD / turn-taking | Silero VAD + `IdlePromptController` | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.85`, `ALLOW_INTERRUPTIONS=true`, `IDLE_TIMEOUT_SECS=15` | `stop_secs=0.8` loại bỏ cắt lời khi ngập ngừng; `confidence=0.85` chặn tạp âm nền gây ảo giác Whisper; tự nhắc khi im lặng |
| Knowledge base | 18 mục FAQ Trung tâm Anh ngữ CPNN (`knowledge/faq.md`) | `KB_TOP_K=2`, `KB_MIN_SCORE=0.22` | So khớp n-gram có trọng số IDF và bỏ dấu tiếng Việt; nâng `min_score` lên `0.22` đẩy retrieval offline từ 95% lên 100% (22/22) và gọn prompt |

## 3. Grounding và an toàn

```mermaid
flowchart TD
    Q["Văn bản từ Groq STT"] --> C{"Chào hỏi /<br/>cảm ơn / tạm biệt?"}
    C -->|có| R1["Trả lời tự nhiên,<br/>không gọi tool"]
    C -->|không| S["Gọi tool search_knowledge(query)"]
    S --> F{"found == true?"}
    F -->|có| R2["Trả lời ≤ 3 câu ngắn,<br/>chỉ dựa trên results,<br/>không markdown/emoji"]
    F -->|không| R3["Từ chối lịch sự:<br/>'Xin lỗi, mình chưa có thông tin này<br/>trong tài liệu.' + gợi ý chủ đề CPNN"]

    classDef ok fill:#e8f5e9,stroke:#43a047,color:#1b5e20
    classDef no fill:#ffebee,stroke:#e53935,color:#b71c1c
    classDef gate fill:#fff3e0,stroke:#fb8c00,color:#e65100
    class R1,R2 ok
    class R3 no
    class C,F gate
```

- **System prompt (`src/voice_agent/prompts.py`):** Bắt buộc trả lời tiếng Việt, tối đa 3 câu ngắn không markdown/emoji/gạch đầu dòng để TTS đọc tự nhiên, luôn gọi `search_knowledge` cho mọi câu hỏi kiến thức và không bịa thông tin.
- **Xử lý `found=false` (`src/voice_agent/tools.py`):** Khi điểm retrieval thấp hơn `KB_MIN_SCORE`, tool trả về `{"found": false, "results": []}` (không gửi nội dung để LLM suy diễn), buộc bot đọc đúng câu từ chối lịch sự.
- **An toàn log và secret:** File `.env` nằm trong `.gitignore`, `cfg.summary()` che API key bằng `mask_secret()`, `TranscriptLogger` chỉ ghi văn bản và số đo latency (không ghi audio, không ghi thông tin nhạy cảm).

## 4. Thí nghiệm tuning

Đo latency tự động bằng `TurnLatencyObserver` (Bài nâng cao C: `UserStoppedSpeakingFrame` → `BotStartedSpeakingFrame`) từ các phiên chạy thật trong `logs/transcript-*.jsonl`, tổng hợp bằng `voice-agent latency`. Mỗi cấu hình hỏi cùng 5 câu cố định (4 câu trong phạm vi gồm 1 câu cố tình ngập ngừng *"Cho em hỏi... ờ..."* + 1 câu ngoài phạm vi *"Giá vàng SJC hôm nay bao nhiêu?"*).

| # | Thay đổi so với baseline | Latency TB (s) | p90 (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 0 | Baseline (`VAD_STOP_SECS=0.2`, `VAD_CONFIDENCE=0.7`, `LLM_MAX_TOKENS=300`, `LLM_TEMPERATURE=0.3`, `KB_MIN_SCORE=0.2`, `KB_TOP_K=3`) | 1.987 | 3.340 | 1 | 4/5 | Cắt lời ngay sau *"Cho em hỏi"* làm câu 3 phải hỏi lại mới đúng; câu trả lời dài hơn do `max_tokens=300` |
| 1 | `VAD_STOP_SECS=0.6`, `VAD_CONFIDENCE=0.85` | 2.114 | 3.096 | 0 | 5/5 | Hết bị cắt lời khi ngập ngừng và chặn được tạp âm gây ảo giác Whisper; chậm hơn baseline ~0.13s |
| 2 | `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.85`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2` | 1.847 | 2.906 | 0 | 5/5 | Nhanh nhất nhờ giới hạn 150 token giúp câu ngắn gọn, TTS tạo âm thanh nhanh hơn; đã kiểm chứng Bonus D tự chào đóng phiên |
| 3 | #2 + `KB_MIN_SCORE=0.22`, `KB_TOP_K=2` *(Cấu hình chốt)* | 1.877 | 3.290 | 0 | 5/5 | Latency gần tương đương #2 (câu từ chối chỉ 0.846s), retrieval offline đạt 100% (22/22) và biết hỏi lại khi STT nghe mơ hồ |

```mermaid
%%{init: {"themeVariables": {"xyChart": {"plotColorPalette": "#5e35b1"}}}}%%
xychart-beta
    title "Latency trung bình theo cấu hình CP4 (giây, đo thật bằng TurnLatencyObserver)"
    x-axis ["#0 baseline", "#1 VAD 0.6", "#2 VAD 0.8 + 150tok", "#3 chốt"]
    y-axis "giây" 0 --> 2.5
    bar [1.987, 2.114, 1.847, 1.877]
```

**Kết luận cấu hình chốt và trade-off:** Chốt **cấu hình #3** (`VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.85`, `LLM_MAX_TOKENS=150`, `LLM_TEMPERATURE=0.2`, `KB_MIN_SCORE=0.22`, `KB_TOP_K=2`). Trade-off: đánh đổi tăng `VAD_STOP_SECS` từ `0.2s` lên `0.8s` để chấm dứt hoàn toàn việc cắt lời khi người dùng ngập ngừng (tăng độ chính xác từ 4/5 lên 5/5), đồng thời bù lại thời gian chờ bằng cách giảm `LLM_MAX_TOKENS` xuống `150` và `KB_TOP_K` xuống `2` nên độ trễ trung bình thực tế còn **1.877s** (thấp hơn cả baseline `1.987s`), đồng thời nâng `KB_MIN_SCORE=0.22` để chặn câu ngoài phạm vi sát biên (retrieval offline đạt 100%).

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Tool trả `found=false`, bot từ chối lịch sự và gợi ý hỏi về khóa học CPNN | Đã kiểm tra trong cả 4 cấu hình CP4 (4/4 từ chối đúng câu giá vàng SJC) |
| STT nghe sai / câu mơ hồ | Bot hỏi lại một câu ngắn để làm rõ | Đã kiểm tra ở cấu hình #3 (STT nghe nhầm *"Tết trình lựa đầu vào có tốt tiền không"* → bot hỏi lại làm rõ trước khi trả lời) |
| Người dùng ngắt lời (barge-in) | Bot dừng phát ngay (nhờ PCM chunk 100ms) và lắng nghe câu mới | Đã kiểm tra trên phiên thật (`interrupted: true` trong transcript) |
| Provider lỗi 401/429/timeout | `voice-agent check --online` kiểm tra key trước khi chạy; `EdgeTTSService` tự fallback sang `gTTS` khi gặp lỗi 1006/timeout | Đã kiểm tra (Deepgram 401 bị phát hiện bởi `check --online`; `edge-tts` lỗi 1006 → chuyển `gtts` ổn định) |
| Người dùng im lặng lâu | Sau `IDLE_TIMEOUT_SECS` (15s) hỏi *"Bạn còn câu hỏi nào khác không?"*; lần im lặng 2 chào tạm biệt và gửi `EndFrame` kết thúc phiên (Bài nâng cao D) | Đã kiểm tra cả unit test (`tests/test_bonus_features.py`) và chạy giọng thật (`transcript-b3194e3a.jsonl`) |

## 6. Tính năng nâng cao đã cài đặt (Bonus C & D)

- **Bài C — Đo latency tự động (`src/voice_agent/latency.py`, `src/voice_agent/cli.py`, `src/voice_agent/bot.py`):**
  - Viết `TurnLatencyObserver` (kế thừa `pipecat.observers.base_observer.BaseObserver`), khử trùng lặp theo `frame.id` khi frame đi qua nhiều processor, đo thời gian monotonic từ `UserStoppedSpeakingFrame` đến `BotStartedSpeakingFrame` và ghi sự kiện `turn_latency` vào `logs/transcript-<session>.jsonl`.
  - Thêm lệnh CLI `voice-agent latency logs/transcript-*.jsonl` hỗ trợ mở rộng glob trên Windows, in số lượt, `avg`, `p50`, `p90`, `min`, `max`.
- **Bài D — Xử lý im lặng và kết thúc hội thoại (`src/voice_agent/idle.py`, `src/voice_agent/config.py`, `src/voice_agent/bot.py`):**
  - Thêm biến `.env` `IDLE_TIMEOUT_SECS` (mặc định `15.0`, hợp lệ `[0, 300]`, `0` để tắt) truyền vào `LLMUserAggregatorParams(user_idle_timeout=...)`.
  - Gắn event handler `on_user_turn_idle`: lần 1 phát `TTSSpeakFrame("Bạn còn câu hỏi nào khác không?")`, lần 2 phát lời chào tạm biệt kèm `EndFrame()` để kết thúc phiên gọn gàng; reset bộ đếm mỗi khi người dùng nói lại (`on_user_turn_stopped`).
- **Kiểm thử:** Toàn bộ logic C & D có unit test trong `tests/test_bonus_features.py` (`pytest -q`: 63/63 passed).

## 7. Reproducibility

- **Môi trường:** Python 3.13.2 · `pipecat-ai` 1.18.0 · `gTTS` 2.5.4 · `edge-tts` 7.4.2 · Windows (PowerShell 5.1) · server chạy local (`localhost:7860`).
- **Lệnh kiểm tra & chạy:**
  ```powershell
  ruff check .
  pytest -q
  voice-agent eval
  voice-agent check --online
  voice-agent run
  voice-agent latency logs/transcript-*.jsonl
  ```
- **Cấu hình chốt (#3):** `LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-120b`, `LLM_TEMPERATURE=0.2`, `LLM_MAX_TOKENS=150`, `STT_PROVIDER=groq`, `STT_MODEL=whisper-large-v3-turbo`, `TTS_PROVIDER=gtts`, `VAD_STOP_SECS=0.8`, `VAD_CONFIDENCE=0.85`, `KB_TOP_K=2`, `KB_MIN_SCORE=0.22`, `ALLOW_INTERRUPTIONS=true`, `IDLE_TIMEOUT_SECS=15`.
