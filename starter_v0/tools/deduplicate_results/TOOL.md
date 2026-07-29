---
name: deduplicate_results
track: team
kind: local_postprocessor
requires_env: []
inputs: [items, match_by]
outputs: [items, original_count, unique_count, duplicate_count]
side_effect: false
---
# deduplicate_results

Removes duplicate items from research results that have already been collected.
It keeps the first matching item and preserves the original item structure and
order.

Use this tool after one or more retrieval tools when their combined results may
contain repeated URLs or titles. It is especially useful before `format`.

Do not use it to search, fetch content, validate whether a URL is reachable, or
format the final answer. `match_by` must be `url`, `title`, or `url_or_title`.
URL matching ignores fragments, trailing slashes, and common tracking query
parameters.
