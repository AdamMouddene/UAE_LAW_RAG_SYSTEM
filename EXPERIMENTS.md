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
- The spacing thresholds were tuned on this PDF. Another law needs its own check.
- Digits and punctuation are covered by the CER on two articles only.
- The English PDF has a few joined words (`thisclause`, `labormarket`), left as they are.
