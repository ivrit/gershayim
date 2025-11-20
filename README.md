# Acronym Collector

Small command-line tool to extract, normalize and group acronyms (Hebrew + Latin) from plain-text corpora and export aggregated counts and example contexts.

## Rationale
- Many corpora (news, web) contain a mixture of acronym surfaces and morphological variants (Hebrew clitics, punctuation, plural/suffix forms).
- This tool focuses on high-precision extraction and conflation so researchers and engineers can get clean counts and example contexts for manual inspection or downstream processing.

## Quick Usage
1. Prepare a directory with one or more text files (one sentence per line is ideal). Example corpus folder used here: `input/data/corpus/`.
2. Run the script:

```bash
python collect_acronyms.py --input_dir input/data/corpus --k 3 --min_freq 5
```

- `--input_dir`: directory of text files to scan.
- `--k`: number of example contexts to store per base acronym (default in examples: 3).
- `--min_freq`: minimum total frequency for a base form to be written to outputs.

If you use the provided virtual environment, run it like:

```bash
/path/to/.venv/bin/python collect_acronyms.py --input_dir input/data/corpus --k 3 --min_freq 5
```

## Inputs
- Plain text files under `--input_dir`. The repository includes a sample subset: `input/data/corpus/heb_news_2020_1M-sentences-10000.txt` (10k lines, indices stripped).
- Sample data is derived from the [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/en/download) Hebrew News 2020 corpus (1M sentences). Full corpus available at: https://downloads.wortschatz-leipzig.de/corpora/heb_news_2020_1M.tar.gz

## Outputs
The script writes three files to the project root:

- `acronyms_grouped.tsv` — grouped summary by normalized base form. Columns: `base_form`, `total_count`, `canonical_surface`, `occurrences` (surface variants with counts).
- `acronyms.tsv` — flat listing; each row `base_acronym`, `surface_form`, `count`.
- `acronyms_examples.jsonl` — one JSON object per base acronym with `examples` (up to `k` examples where the surface was found), and `total_count`.

Example snippet (from `acronyms_grouped.tsv`):

```
base_form\ttotal_count\tcanonical_surface\toccurrences
ארהב\t78\tבארה"ב\tבארה"ב freq: 40 | ארה"ב freq: 29 | ...
נכל\t46\tמנכ"ל\tמנכ"ל freq: 26 | מנכ"לית freq: 5 | ...
```

## How it works — Extraction

- Sentence splitting: sentences are read line-by-line (one sentence per line is the recommended input format).
- Candidate detection: a compiled regular expression detects likely acronym surfaces. Patterns include:
  - Hebrew forms using geresh/gershayim (e.g., `מנכ\"ל`, `בג\"ץ`) and single-quote variants (e.g., `ד'ר`/`ד\"ר`).
  - Latin-style acronyms (all-caps sequences, possibly with dots or hyphens, or digits, e.g., `IDF`, `U.N.`, `F-16`).
- Heuristics: each match is validated (length, character class checks, punctuation checks) to reduce false positives.
- Quote normalization: Unicode quotes and Hebrew geresh/gershayim are mapped to consistent ASCII representations before further processing.

## How it works — Normalization & Grouping

- Surface normalization: remove surrounding quotes, dots and normalize punctuation.
- Hebrew-specific normalization:
  - Strip common clitic prefixes (prepositions, conjunctions) and productive suffixes (feminine/construct/plural endings) to derive a `base_form`.
  - Normalize final-letter forms (so ך/כ etc. are conflated) when computing the base form.
- Latin normalization: remove interspersed dots/hyphens and preserve digits where meaningful.
- Plausibility filter: bases that are too short, contain invalid characters or are unlikely to be acronyms are discarded.
- Counting & examples: occurrences are tallied in Counters keyed by base form; example contexts (with the matched surface marked) are stored for up to `k` occurrences per base.

## Implementation notes
- Entry point: `collect_acronyms.py`. Core functions implement detection (`ACRONYM_RE`, `looks_like_acronym`), normalization (`normalize_quotes`, `normalize_acronym`), plausibility checks (`plausible_base`), and I/O (walk directory, mine files, export grouped/flat/jsonl).
- The code favors precision (conservative regex + heuristics) over recall; tweak `ACRONYM_RE` and the heuristics if you need to expand recall to more forms.

## Common tweaks
- To include rarer acronyms, lower `--min_freq`.
- To collect more contexts per base, increase `--k`.
- To run on the full `heb_news_2020_1M` dataset (larger, slower):

```bash
python collect_acronyms.py --input_dir input/data/heb_news_2020_1M --k 5 --min_freq 2
```

## Next steps / Ideas
- Add a small CLI flag to output compressed JSON/TSV for large runs.
- Add an optional post-processing step to merge similar Latin bases (e.g., `U.N.` and `UN`).
- Add unit tests for the normalization pipeline to lock expected base forms for common Hebrew acronyms.


---

## Citation

If you use Gershayim in your research, please cite:

```bibtex
@software{ordan2025gershayim,
  author = {Ordan, Noam},
  title = {Gershayim: A Tool for Hebrew and Latin Acronym Extraction and Normalization},
  year = {2025},
  url = {https://github.com/ivrit/gershayim}
}
```

**Plain text citation:**

Ordan, N. (2025). *Gershayim: A Tool for Hebrew and Latin Acronym Extraction and Normalization*. https://github.com/ivrit/gershayim
