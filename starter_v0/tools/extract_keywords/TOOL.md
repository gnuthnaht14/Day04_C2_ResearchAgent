---
name: extract_keywords
track: bonus
kind: local_formatter
provider: local
requires_env: []
inputs: [text, top_n]
outputs: [keywords, count, top_n_requested]
side_effect: false
requires_confirmation: false
---

# extract_keywords

Tool dùng để phân tích văn bản và trích xuất danh sách các từ khóa chính (keywords) xuất hiện phổ biến nhất trong nội dung, hỗ trợ tóm tắt hoặc chuẩn bị từ khóa cho các bước tìm kiếm tiếp theo.
