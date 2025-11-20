# collect_acronyms.py — Hebrew/Latin acronym miner (strict) + grouped output
# Usage:
#   python collect_acronyms.py --input_dir corpus_texts --k 5 --min_freq 2
#
# Outputs:
#   - acronyms_grouped.tsv  (one row per base_form with all surface variants + freqs)
#   - acronyms.tsv          (flat listing)
#   - acronyms_examples.jsonl  (up to K examples per base_form)

import os, re, json, argparse
from collections import defaultdict, Counter

# -------------------- Config --------------------

# Hebrew clitic prefixes (strip repeatedly at start)
HEB_PREFIXES = ("ו","ב","כ","ל","מ","ש","ה")
# Productive suffixes commonly seen on acronyms (extend as needed)
HEB_SUFFIXES = ("יות","ית","ים","ות","ון","ניק","יסט","ה","ו")

# Normalize various Unicode quotes to ASCII ' / "
QUOTE_MAP = {
    # single quotes / apostrophes / primes
    "\u2018": "'",  # ‘
    "\u2019": "'",  # ’
    "\u2032": "'",  # ′
    "\u02BC": "'",  # ʼ
    "\uFF07": "'",  # ＇
    "\u05F3": "'",  # Hebrew geresh
    "\u0060": "'",  # `
    "\u00B4": "'",  # ´
    # double quotes / double primes
    "\u201C": '"',  # “
    "\u201D": '"',  # ”
    "\u2033": '"',  # ″
    "\u05F4": '"',  # Hebrew gershayim
    "\uFF02": '"',  # ＂
}
def normalize_quotes(s: str) -> str:
    # strip invisible direction marks
    s = s.replace("\u200F", "").replace("\u200E", "")  # RLM / LRM
    return "".join(QUOTE_MAP.get(ch, ch) for ch in s)

# Final letters → normal forms (for base conflation)
FINAL_MAP = str.maketrans("ךםןףץ", "כמנפצ")
def normalize_final_forms(s: str) -> str:
    return s.translate(FINAL_MAP)

# Strict acronym patterns (after quote normalization)
# A) Hebrew with internal double-quote: מנכ"ל, בג"ץ, דו"ח  → quote is between Hebrew letters
HEB_DBL_INTERNAL = r"(?<!\w)(?:[\u0590-\u05FF]{1,10}\"[\u0590-\u05FF]{1,10})(?!\w)"
# B) Hebrew with single-quote ONLY at the end: ד"ר, ר'
HEB_SINGLE_END   = r"(?<!\w)(?:[\u0590-\u05FF]{1,10}')(?!\w)"
# C) Latin ALL-CAPS acronyms with optional dots/hyphens/digits: IDF, U.N., F-16, B2B
LAT_ACR_RE       = r"(?<!\w)(?:[A-Z]{2,}(?:[-\.][A-Z0-9]{1,})*)(?!\w)"

ACRONYM_RE = re.compile(f"{HEB_DBL_INTERNAL}|{HEB_SINGLE_END}|{LAT_ACR_RE}")

# Simple sentence splitter (cheap and cheerful)
SENT_SPLIT = re.compile(r"(?<=[\.\?\!])\s+|\n{2,}")

# -------------------- Normalization helpers --------------------

def strip_geresh(s: str) -> str:
    # remove ASCII quotes used in acronyms (after quote normalization)
    return s.replace('"', "").replace("'", "")

def strip_prefixes(token: str) -> str:
    out = token
    changed = True
    while changed and len(out) > 1:
        changed = False
        for p in HEB_PREFIXES:
            if out.startswith(p) and len(out) > 1:
                out = out[len(p):]
                changed = True
    return out

def strip_suffixes(token: str) -> str:
    for suf in sorted(HEB_SUFFIXES, key=len, reverse=True):
        if token.endswith(suf) and len(token) > len(suf):
            return token[:-len(suf)]
    return token

def normalize_acronym(surface: str) -> str:
    # Build a base form for conflation:
    # 1) remove quotes
    s = strip_geresh(surface)
    # 2) remove dots (so UN == U.N.)
    s = s.replace(".", "")
    # 3) if Hebrew letters present, strip clitic prefixes/suffixes
    if re.search(r"[\u0590-\u05FF]", s):
        s = strip_prefixes(s)
        s = strip_suffixes(s)
        s = normalize_final_forms(s)
    else:
        # Latin: unify finals irrelevant; keep hyphens as-is (per user request)
        pass
    return s

def looks_like_acronym(surface: str) -> bool:
    s = surface.strip()
    # Reject if ends with a double-quote (typographic closing mark)
    if s.endswith('"'):
        return False
    # Hebrew with INTERNAL double-quote: must have something before & after the quote
    if '"' in s and re.search(r"[\u0590-\u05FF]", s):
        q = s.find('"')
        if 0 < q < len(s) - 1:
            return True
    # Hebrew with single-quote ONLY AT END (e.g., ד"ר, ר')
    if s.endswith("'") and re.fullmatch(r"[\u0590-\u05FF]{1,10}'", s):
        return True
    # Latin ALL-CAPS acronyms (dots/hyphens/digits allowed)
    if re.fullmatch(r"[A-Z0-9]{2,}(?:[-\.][A-Z0-9]{1,})*", s):
        return True
    return False

def plausible_base(s: str) -> bool:
    # After normalization, keep if at least 2 alnum chars remain
    core = re.sub(r"[^\w]", "", s, flags=re.UNICODE)
    return len(core) >= 2

# -------------------- Core mining --------------------

def mine_file(path: str, k: int, counts_by_base, counts_by_surface, examples):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read()
    except Exception:
        return
    text = normalize_quotes(raw)

    sentences = [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]
    for sent in sentences:
        for m in ACRONYM_RE.finditer(sent):
            surface = m.group(0)
            if not looks_like_acronym(surface):
                continue
            base = normalize_acronym(surface)
            if not plausible_base(base):
                continue
            counts_by_base[base] += 1
            counts_by_surface[(base, surface)] += 1
            if len(examples[base]) < k:
                ex = sent.replace(surface, f"⟦{surface}⟧", 1)
                if ex not in examples[base]:
                    examples[base].append(ex)

def walk_dir(input_dir: str, k: int):
    counts_by_base = Counter()
    counts_by_surface = Counter()
    examples = defaultdict(list)
    files_seen = 0
    for root, _, files in os.walk(input_dir):
        for name in files:
            if name.lower().endswith(".txt"):
                files_seen += 1
                mine_file(os.path.join(root, name), k, counts_by_base, counts_by_surface, examples)
    return files_seen, counts_by_base, counts_by_surface, examples

# -------------------- Export --------------------

def export_grouped(counts_by_base, counts_by_surface, out_path="acronyms_grouped.tsv"):
    # base_form \t total \t canonical_surface \t s1 freq:X | s2 freq:Y | ...
    by_base = defaultdict(list)
    for (base, surface), c in counts_by_surface.items():
        by_base[base].append((surface, c))

    with open(out_path, "w", encoding="utf-8") as w:
        w.write("base_form\ttotal_count\tcanonical_surface\toccurrences\n")
        # sort bases by total desc
        for base in sorted(by_base.keys(), key=lambda b: -counts_by_base[b]):
            variants = sorted(by_base[base], key=lambda sc: -sc[1])
            canonical_surface, _ = variants[0]  # most frequent variant
            variants_str = " | ".join(f"{s} freq: {c}" for s, c in variants)
            w.write(f"{base}\t{counts_by_base[base]}\t{canonical_surface}\t{variants_str}\n")

def export_flat(counts_by_base, counts_by_surface, out_path="acronyms.tsv"):
    items = []
    for (base, surface), c in counts_by_surface.items():
        items.append((base, surface, c, counts_by_base[base]))
    items.sort(key=lambda x: (-x[3], -x[2], x[0], x[1]))
    with open(out_path, "w", encoding="utf-8") as w:
        w.write("base_acronym\tsurface_form\tcount\n")
        for base, surface, c, _ in items:
            w.write(f"{base}\t{surface}\t{c}\n")

def export_examples(examples, counts_by_base, k: int, out_path="acronyms_examples.jsonl"):
    with open(out_path, "w", encoding="utf-8") as w:
        for base in sorted(examples, key=lambda b: -counts_by_base[b]):
            w.write(json.dumps({
                "base_acronym": base,
                "total_count": counts_by_base[base],
                "examples": examples[base][:k]
            }, ensure_ascii=False) + "\n")

# -------------------- Main --------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input_dir", required=True)
    ap.add_argument("--k", type=int, default=5, help="Examples per base form.")
    ap.add_argument("--min_freq", type=int, default=2, help="Keep bases with total freq >= this.")
    args = ap.parse_args()

    files_seen, counts_by_base, counts_by_surface, examples = walk_dir(args.input_dir, args.k)

    # Filter low-frequency bases
    low = {b for b, c in counts_by_base.items() if c < args.min_freq}
    for b in low:
        counts_by_base.pop(b, None)
        examples.pop(b, None)
    counts_by_surface = Counter({k: v for k, v in counts_by_surface.items() if k[0] not in low})

    if not counts_by_base:
        print(f"[INFO] No acronym results. Files: {files_seen}. "
              f"Try --min_freq 1 and ensure text has forms like מנכ\"ל, בג\"ץ, ד\"ר, IDF, U.N., F-16.")
        return

    export_grouped(counts_by_base, counts_by_surface, "acronyms_grouped.tsv")
    export_flat(counts_by_base, counts_by_surface, "acronyms.tsv")
    export_examples(examples, counts_by_base, args.k, "acronyms_examples.jsonl")

    kept = sum(counts_by_base.values())
    print(f"[OK] Files: {files_seen} | Bases kept: {len(counts_by_base)} | Total occurrences: {kept}")
    print("[OK] Wrote acronyms_grouped.tsv, acronyms.tsv, acronyms_examples.jsonl")

if __name__ == "__main__":
    main()
