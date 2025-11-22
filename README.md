# Gershayim

Extract and normalize Hebrew and Latin acronyms from text corpora. Outputs clean, grouped results suitable for manual review or downstream processing.

## Why this exists

Text corpora (news, web, social media) contain acronyms in various forms: morphological variants with Hebrew clitics, different punctuation styles, plural forms. This tool detects and normalizes them so you get clean frequency counts and example contexts without manually sifting through dozens of variants of the same acronym.

## Quick start

```bash
python collect_acronyms.py --input_dir corpus/ --k 5 --min_freq 2 --output_dir results/
```

**Arguments:**
- `--input_dir` — directory with .txt files
- `--k` — number of example sentences per acronym (default: 5)
- `--min_freq` — minimum frequency threshold (default: 2)
- `--output_dir` — where to write outputs (default: current directory)

## Sample data

The repo includes 10,000 sample sentences from the [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/en/download) Hebrew News 2020 corpus in `input/data/corpus/`. 

Full corpus: https://downloads.wortschatz-leipzig.de/corpora/heb_news_2020_1M.tar.gz

## Output files

The tool generates three files:

**`acronyms_grouped.tsv`** — grouped view by normalized form  
```
base_form    total_count    canonical_surface    occurrences
ארהב         78             בארה"ב               בארה"ב freq: 40 | ארה"ב freq: 29 | ...
נכל          46             מנכ"ל                מנכ"ל freq: 26 | מנכ"לית freq: 5 | ...
```

**`acronyms.tsv`** — flat listing
```
base_acronym    surface_form    count
ארהב            בארה"ב          40
ארהב            ארה"ב           29
```

**`acronyms_examples.jsonl`** — example contexts with highlighting
```json
{"base_acronym":"ארהב","total_count":78,"examples":["...⟦ארה\"ב⟧...",...]}
```

## How it works

**Detection:** Regex patterns match Hebrew acronyms with geresh/gershayim (מנכ"ל, בג"ץ, ד"ר) and Latin all-caps forms (IDF, U.N., F-16).

**Normalization:** 
- Unicode quotes normalized to ASCII
- Hebrew: strip prefixes (ו, ב, כ, ל, מ, ש, ה) and suffixes (plurals, construct forms)
- Hebrew: normalize final letters (ך→כ, ם→מ, etc.)
- Latin: remove dots/hyphens, preserve digits

**Filtering:** Keeps only plausible acronyms (min 2 alphanumeric characters after normalization) above the frequency threshold.

## Tweaking

Lower `--min_freq` to include rare acronyms. Increase `--k` for more example contexts. Edit `ACRONYM_RE` patterns in the code for different detection rules (currently favors precision over recall).

## Technical notes

- Processes files in ~10KB chunks to handle large corpora without loading entire files into memory
- Uses sets for O(1) duplicate checking
- Reports files that couldn't be processed
- Conservative regex patterns reduce false positives

## Citation

If you use this in published work:

```bibtex
@software{ordan2025gershayim,
  author = {Ordan, Noam},
  title = {Gershayim: Hebrew and Latin Acronym Extraction},
  year = {2025},
  url = {https://github.com/ivrit/gershayim}
}
```

## License

MIT
