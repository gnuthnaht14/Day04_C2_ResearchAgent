# Agent Eval Playground — Live Research Agent UI

Giao diện **Pastel Lavender Glassmorphism** đã được nối với research
agent trong `starter_v0/`. Backend tái sử dụng `run_model_tool_loop` từ
`starter_v0/chat.py`, thực thi tool thật và lưu transcript thật.

## Cách chạy

Từ thư mục gốc repository trên Windows PowerShell:

```powershell
cd starter_v0
.\.venv\Scripts\Activate.ps1
python app.py --provider openrouter --version v2
```

Mở `http://127.0.0.1:8501`. Không mở `index.html` trực tiếp vì
frontend cần API do `starter_v0/app.py` cung cấp. Tailwind, Lucide và Google
Fonts tải qua CDN nên giao diện cần internet để hiển thị đúng style.

## Tech

- HTML + Tailwind Play CDN
- Lucide Icons (CDN)
- Plus Jakarta Sans + JetBrains Mono (Google Fonts)
- Vanilla JS gọi API local
- Python `ThreadingHTTPServer` trong `starter_v0/app.py`
- Agent loop dùng chung với CLI trong `starter_v0/chat.py`

## Đã triển khai theo yêu cầu (`yeucau.md`)
- **Top Bar (§1.1):** dropdown Provider / Model / artifact_version, nút Run Single-case / Run Suite, toggle Single vs Side-by-Side.
- **Left Column (§1.2):** Saved Runs list (PASS/FAIL/ERROR + version label), search/chip filter, filter theo failure type & tool name, Quick Exports (Run JSON / Transcript JSON / Evidence ZIP).
- **Middle Panel (§1.3):** Request editor + Final Response card (cặp nổi bật ở vị trí trang trọng), Rounds Timeline với nhãn `Round N — [User/Assistant/Tool]`, timestamp, elapsed_ms, phân biệt Assistant text vs Tool Call.
- **Right Column (§1.4):** Artifact Metadata card, Per-case Metrics + PASS/FAIL, Selected Event Inspector (tabs Arguments/Result/Error), Safety Boundary panel.
- **Core #1–#8:** Request/Final Response, trace round/tool events, transcript timeline, version metadata, export buttons, saved runs, visual Tool-vs-Assistant, safety confirmation boundary.
- **Nice-to-have:** Expandable tool rows với 3 tab, Side-by-Side Compare (v0 FAIL vs v1.2 PASS với diffing highlight), Replay button, Evidence export button, Safety Confirm Modal (`auto_send=false`, toggle `confirmed: true`).

## Dữ liệu thật được hiển thị

- response cuối cùng của agent;
- từng round, tool name, arguments và result/error;
- provider, model và artifact version;
- danh sách `starter_v0/runs/*.json`;
- transcript lưu vào `starter_v0/transcripts/*.transcript.json`.

Nút Run Suite được giữ ở trạng thái disabled; dùng `run_eval.py` cho suite
eval. Side-by-Side cũng đang ẩn cho đến khi được nối với hai run thật.
