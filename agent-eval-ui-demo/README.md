# Agent Eval Playground — Demo UI/UX

Giao diện **demo tĩnh** (không nối backend) cho Agent Trace/Eval Playground, áp dụng phong cách **Pastel Lavender Glassmorphism** từ `AI_Chat_UI_Style_Config_and_Prompt.md` lên bộ yêu cầu chức năng trong `yeucau.md`.

## Cách chạy
Không cần build. Chỉ cần mở:

```bash
open index.html
```

Hoặc kéo file `index.html` thẳng vào trình duyệt. Tailwind + Lucide + Google Fonts tải qua CDN (cần internet).

## Tech
- HTML tĩnh + Tailwind Play CDN (config custom theo §3 design system)
- Lucide Icons (CDN)
- Plus Jakarta Sans + JetBrains Mono (Google Fonts)
- Vanilla JS cho tương tác demo

## Đã triển khai theo yêu cầu (`yeucau.md`)
- **Top Bar (§1.1):** dropdown Provider / Model / artifact_version, nút Run Single-case / Run Suite, toggle Single vs Side-by-Side.
- **Left Column (§1.2):** Saved Runs list (PASS/FAIL/ERROR + version label), search/chip filter, filter theo failure type & tool name, Quick Exports (Run JSON / Transcript JSON / Evidence ZIP).
- **Middle Panel (§1.3):** Request editor + Final Response card (cặp nổi bật ở vị trí trang trọng), Rounds Timeline với nhãn `Round N — [User/Assistant/Tool]`, timestamp, elapsed_ms, phân biệt Assistant text vs Tool Call.
- **Right Column (§1.4):** Artifact Metadata card, Per-case Metrics + PASS/FAIL, Selected Event Inspector (tabs Arguments/Result/Error), Safety Boundary panel.
- **Core #1–#8:** Request/Final Response, trace round/tool events, transcript timeline, version metadata, export buttons, saved runs, visual Tool-vs-Assistant, safety confirmation boundary.
- **Nice-to-have:** Expandable tool rows với 3 tab, Side-by-Side Compare (v0 FAIL vs v1.2 PASS với diffing highlight), Replay button, Evidence export button, Safety Confirm Modal (`auto_send=false`, toggle `confirmed: true`).

> Đây chỉ là giao diện demo — toàn bộ dữ liệu là mock cứng inline trong `index.html` (theo `RunObject` schema §4 của `yeucau.md`).