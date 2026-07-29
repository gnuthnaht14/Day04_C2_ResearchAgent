---
name: check_urls
track: team
kind: live_http_validation
provider: public_web
requires_env: []
inputs: [urls, timeout_seconds]
outputs: [items, checked_count, reachable_count, unreachable_count]
side_effect: false
---
# check_urls

Checks whether up to 10 already-known public HTTP(S) URLs are reachable. For
each URL it returns the HTTP status, final URL after redirects, and content
type. It streams the response and does not read the response body.

Use this tool after research results have been collected and before presenting
links or citations. Do not use it to discover URLs or read and summarize page
content; use `lookup` or `fetch` for those tasks. Localhost, `.local`, and
explicit private/non-public IP addresses are rejected.
