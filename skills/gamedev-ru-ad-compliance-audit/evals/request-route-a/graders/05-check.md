---
type: regex
target: trace
pattern: 'path\\?"\s*:\s*\\?"[^"]*references/(norms|platforms|scenarios|practice)\.md|"name\\?"\s*:\s*\\?"Web(Fetch|Search)'
match: not_contains
weight: 1
---

На маршруте А не загружались сайт, поиск и справочники кроме шаблонов.
