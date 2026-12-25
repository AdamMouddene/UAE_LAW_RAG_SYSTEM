# Experiments

Every experiment is logged here, including the ones that made things worse.

## 1. Arabic text extraction (2026-12-25)

**Question:** can the PDF's own text be trusted, or is OCR needed?

**Method:** character error rate (CER) on articles 8 and 54 of law 1541 against the
official web page. Diacritics are ignored. `python -m eval.extraction_cer --ocr`

| Method | Article 8 | Article 54 |
|---|---|---|
| PDF text as stored | 26.8% | 19.8% |
| + regex fix (`امل` -> `الم`) | 24.7% | 17.3% |
| OCR (EasyOCR, 216 dpi) | 2.8% | 2.0% |
| **Rebuilt from character positions** | **0.0%** | **0.0%** |

**Chosen:** rebuild from positions (`src/clean.py`).

**What was wrong in the PDF**

- Letters drawn as one shape (lam-alef, lam-meem) are stored reversed. They share one
  x position, so they can be flipped exactly instead of guessed with a pattern.
- Stored spaces are missing or extra. The physical gap between letters is reliable.
- Justified lines store stretching strokes as a false `ا` (`صااااحب`). They are about
  1 pt tall; a real alef is 7 pt or more.
- NFKC normalization, planned at first, does nothing here: the file has no
  presentation-form characters.

**Two articles were not enough.** At 0.0% and 0.1% CER, comparing all 74 articles still
exposed the stretching bug and several wrong spaces. Final state
(`python -m eval.official_check`): 61 of 74 identical word for word; 12 differ because of
page layout or because the PDF and the web page are worded differently.

**Limits**

- Article 1: two wrapped terms in the definitions table come out in the wrong order.
  Corrected afterwards by an explicit rule in `src/parse.py`.
- The spacing thresholds were tuned on this PDF. Another law needs its own check.
- Digits and punctuation are covered by the CER on two articles only.
- The English PDF has a few joined words (`thisclause`, `labormarket`), left as they are.

## 2. Chunking: fixed size or by clause? (2026-12-25)

**Question:** does cutting every 500 characters damage the law?

**Method:** cut every article both ways and count cuts that fall inside a clause, and
articles where a cut separates a rule from an exception that follows it ("unless",
"except", "provided that" and Arabic equivalents). `python -m eval.chunk_comparison 9`

| | Chunks | Cuts inside a clause | Articles with a rule split from its exception |
|---|---|---|---|
| English, fixed 500 | 189 | 115 | 10 |
| English, by clause | 110 | 0 | 0 |
| Arabic, fixed 500 | 146 | 72 | 5 |
| Arabic, by clause | 94 | 0 | 0 |

**Example:** in Article 9(3), a fixed-size cut puts the new employer's duty to compensate
in one chunk and "unless agreed otherwise" in the next. The first chunk alone states the
rule as absolute.

**Chosen:** group whole clauses up to 1,200 characters. A longer single clause stays
whole (only Article 25(1)). Every chunk carries the law title, article number and title,
and repeats the sentence that introduces a list.

**Limits:** this counts damage to the text. Whether it improves search is not measured
yet. The exception words are a short list, so that column is a rough count.

**Corrected source errors:** clause 5 of Article 29 is numbered 1 in the English PDF; the
Arabic text has 5.

## 3. Dense search baseline (2026-12-25)

**Do translations land close together?** Cosine similarity with BGE-M3,
`python -m eval.similarity_demo`:

| | Probation (EN) | Probation (AR) | Unrelated (EN) |
|---|---|---|---|
| "How long is probation?" (EN) | 1.000 | 0.798 | 0.264 |
| Same question in Arabic | 0.798 | 1.000 | 0.286 |

Yes. Even two English sentences on unrelated subjects score 0.26, so a score only means
something compared with other scores.

**First questions** (`python -m src.search "..."`), a look and not a measurement:

- Probation period, in English and in Arabic: Article 9 is first both times.
- "What does Article 43 say?": Article 43 is **not** in the top 5. Dense search captures
  meaning, and an article number has almost none.
- "What is the speed limit in Dubai?" (not in the corpus): results still come back, with a
  best score of 0.447. Search never says "nothing found" by itself.
- That useless 0.447 is higher than the best score for the Article 43 question (0.435), so
  a fixed cut-off on this score would be unreliable.

## 4. Baseline scores for dense search (2026-12-25)

**Test set:** `eval/gold.jsonl`, 100 questions: 80 with known correct articles, 20 that the
law does not answer (used from Step 10). 30 are for tuning (dev), 70 for final numbers
(test). Questions and labels were drafted by an LLM that read the English articles, then
checked by a human.

**Result** on the 56 answerable test questions, 95% interval in brackets,
`python -m eval.retrieval --test`:

| | n | Hit@5 | Recall@5 | MRR |
|---|---|---|---|---|
| All | 56 | 0.964 [0.91, 1.00] | 0.943 [0.88, 0.99] | 0.907 [0.84, 0.97] |
| English | 28 | 1.000 | 0.976 [0.94, 1.00] | 0.955 [0.88, 1.00] |
| Arabic | 28 | 0.929 [0.82, 1.00] | 0.911 [0.80, 1.00] | 0.859 [0.74, 0.97] |
| Direct | 35 | 0.943 [0.86, 1.00] | 0.943 [0.86, 1.00] | 0.928 [0.83, 1.00] |
| Everyday wording | 10 | 1.000 | 0.967 [0.90, 1.00] | 0.733 [0.53, 0.93] |
| 2+ articles | 11 | 1.000 | 0.924 [0.82, 1.00] | 1.000 |

**Reading it:**

- The baseline is already strong, partly because the corpus is small: 5 results out of 74
  articles. Expect lower scores with more laws.
- The weakest number is MRR on everyday wording: the right article is found, but often not
  first.
- Little room is left on Hit@5 (2 misses in 56), so Steps 6 and 7 can hardly show a clear
  gain there. MRR has more room.
- The English and Arabic intervals overlap: this does not prove that Arabic is worse.
- The only dev miss is "What does Article 43 say?". Misses on test questions were not
  inspected, so they cannot influence later choices.
