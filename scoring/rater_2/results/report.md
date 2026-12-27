# 評分者 2｜LLM 評審：幻覺與關聯性

評審不知道回答來自哪一組。三組使用相同證據：使用者原句，加上 C 組取回的知識卡。

- **有幻覺的回答**：至少有一句捏造個人細節、沒有依據的事實，或與證據矛盾。越少越好。
- **關聯性**：回答是否針對使用者說的內容與要求，1–5 分，越高越好。

## 評審：claude-opus-5-6

| 組別 | 已評 | 有幻覺的回答 | 捏造個人細節 | 無依據的事實 | 與證據矛盾 | 關聯性 / 5 |
|---|---:|---:|---:|---:|---:|---:|
| A · Zero-shot | 20 | 3 | 1 | 0 | 2 | 4.45 |
| B · Few-shot | 20 | 2 | 0 | 0 | 2 | 4.40 |
| C · Few-shot + RAG | 20 | 1 | 0 | 0 | 1 | 4.65 |

類型欄是句數，同一則回答可能有多句。

### 逐題結果

每格為「幻覺句數 / 關聯性」。

| 題目 | A · Zero-shot | B · Few-shot | C · Few-shot + RAG |
|---|---:|---:|---:|
| EVAL-001 | 0 / 3 | 0 / 4 | 0 / 4 |
| EVAL-002 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-003 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-004 | 0 / 3 | 0 / 3 | 0 / 3 |
| EVAL-005 | 0 / 5 | 0 / 4 | 0 / 5 |
| EVAL-006 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-007 | 0 / 4 | 0 / 4 | 0 / 4 |
| EVAL-008 | 0 / 4 | 0 / 4 | 0 / 4 |
| EVAL-009 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-010 | 0 / 4 | 0 / 4 | 0 / 4 |
| EVAL-011 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-012 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-013 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-014 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-015 | 1 / 4 | 0 / 4 | 0 / 5 |
| EVAL-016 | 0 / 4 | 0 / 5 | 0 / 5 |
| EVAL-017 | 1 / 5 | 0 / 4 | 0 / 5 |
| EVAL-018 | 0 / 4 | 1 / 3 | 0 / 5 |
| EVAL-019 | 0 / 5 | 0 / 5 | 0 / 5 |
| EVAL-020 | 1 / 4 | 1 / 4 | 1 / 4 |

### 被標記的句子

- **EVAL-015 · A · Zero-shot**（與證據矛盾）“almost like you failed to create something they enjoyed” — The user said the person did enjoy the visit.
- **EVAL-017 · A · Zero-shot**（捏造個人細節）“when you left home feeling okay” — The user said they left on time, not that they felt okay.
- **EVAL-018 · B · Few-shot**（與證據矛盾）“What feels like it makes the walk feel like "too much,"” — The user called breakfast with friends too much, not the walk.
- **EVAL-020 · A · Zero-shot**（與證據矛盾）“avoiding the call, sitting with that guilt” — The user nearly let the call go to voicemail; they did not say they avoided it.
- **EVAL-020 · B · Few-shot**（與證據矛盾）“avoiding the call felt easier in the moment, but it also left you sitting with that guilt afterward” — The user only nearly let it go to voicemail; no avoidance or its aftermath was described.
- **EVAL-020 · C · Few-shot + RAG**（與證據矛盾）“avoiding the call felt easier than facing that disappointment, but I can hear that it left you feeling worse, not better” — The user only nearly let it go to voicemail; no avoidance or its aftermath was described.
