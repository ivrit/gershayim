#!/usr/bin/env python3
# Extract and normalize Hebrew and Latin acronyms from text corpora.

import os, re, json, argparse, sys
from collections import defaultdict, Counter

HEB_PREFIXES = ("ו","ב","כ","ל","מ","ש","ה")
HEB_SUFFIXES = ("יות","ית","ים","ות","ון","ניק","יסט","ה","ו")

QUOTE_MAP = {
    "\u2018": "'", "\u2019": "'", "\u2032": "'", "\u02BC": "'",
    "\uFF07": "'", "\u05F3": "'", "\u0060": "'", "\u00B4": "'",
    "\u201C": '"', "\u201D": '"', "\u2033": '"', "\u05F4": '"', "\uFF02": '"',
}

def normalize_quotes(s):
    s = s.replace("\u200F", "").replace("\u200E", "")
    return "".join(QUOTE_MAP.get(ch, ch) for ch in s)

FINAL_MAP = str.maketrans("ךםןףץ", "כמנפצ")

def normalize_final_forms(s):
    return s.translate(FINAL_MAP)

# מנכ"ל, בג"ץ
HEB_DBL_INTERNAL = r"(?<!\w)(?:[\u0590-\u05FF]{1,10}\"[\u0590-\u05FF]{1,10})(?!\w)"
# ד"ר, ר'
HEB_SINGLE_END   = r"(?<!\w)(?:[\u0590-\u05FF]{1,10}')(?!\w)"
# IDF, U.N., F-16
LAT_ACR_RE       = r"(?<!\w)(?:[A-Z]{2,}(?:[-\.][A-Z0-9]{1,})*)(?!\w)"

ACRONYM_RE = re.compile(f"{HEB_DBL_INTERNAL}|{HEB_SINGLE_END}|{LAT_ACR_RE}")
SENT_SPLIT = re.compile(r"(?<=[\.\?\!])\s+|\n{2,}")

def strip_geresh(s):
    return s.replace('"', "").replace("'", "")

def strip_prefixes(token):
    out = token
    changed = True
    while changed and len(out) > 1:
        changed = False
        for p in HEB_PREFIXES:
            if out.startswith(p) and len(out) > 1:
                out = out[len(p):]
                changed = True
    return out

def strip_suffixes(token):
    for suf in sorted(HEB_SUFFIXES, key=len, reverse=True):
        if token.endswith(suf) and len(token) > len(suf):
            return token[:-len(suf)]
    return token

def normalize_acronym(surface):
    s = strip_geresh(surface)
    s = s.replace(".", "")
    if re.search(r"[\u0590-\u05FF]", s):
        s = strip_prefixes(s)
        s = strip_suffixes(s)
        s = normalize_final_forms(s)
    return s

def looks_like_acronym(surface):
    s = surface.strip()
    if s.endswith('"'):
        return False
    if '"' in s and re.search(r"[\u0590-\u05FF]", s):
        q = s.find('"')
        if 0 < q < len(s) - 1:
            return True
    if s.endswith("'") and re.fullmatch(r"[\u0590-\u05FF]{1,10}'", s):
        return True
    if re.fullmatch(r"[A-Z0-9]{2,}(?:[-\.][A-Z0-9]{1,})*", s):
        return True
    return False

def plausible_base(s):
    core = re.sub(r"[^\w]", "", s, flags=re.UNICODE)
    return len(core) >= 2

def mine_file(path, k, counts_by_base, counts_by_surface, examples, examples_seen):
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            buffer = ""
            for line in f:
                buffer += line
                if len(buffer) > 10000 or "\n\n" in buffer:
                    process_text_chunk(buffer, k, counts_by_base, counts_by_surface, examples, examples_seen)
                    buffer = ""
            if buffer:
                process_text_chunk(buffer, k, counts_by_base, counts_by_surface, examples, examples_seen)
        return None
    except Exception as e:
        return str(e)

def process_text_chunk(raw, k, counts_by_base, counts_by_surface, examples, examples_seen):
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
                if ex not in examples_seen[base]:
                    examples_seen[base].add(ex)
                    examples[base].append(ex)

def walk_dir(input_dir, k):
    counts_by_base = Counter()
    counts_by_surface = Counter()
    examples = defaultdict(list)
    examples_seen = defaultdict(set)
    files_seen = 0
    files_skipped = []
    
    for root, _, files in os.walk(input_dir):
        for name in files:
            if name.lower().endswith(".txt"):
                files_seen += 1
                path = os.path.join(root, name)
                error = mine_file(path, k, counts_by_base, counts_by_surface, examples, examples_seen)
                if error:
                    files_skipped.append((path, error))
    
    return files_seen, counts_by_base, counts_by_surface, examples, files_skipped

def export_grouped(counts_by_base, counts_by_surface, out_path="acronyms_grouped.tsv"):
    by_base = defaultdict(list)
    for (base, surface), c in counts_by_surface.items():
        by_base[base].append((surface, c))

    with open(out_path, "w", encoding="utf-8") as w:
        w.write("base_form\ttotal_count\tcanonical_surface\toccurrences\n")
        for base in sorted(by_base.keys(), key=lambda b: -counts_by_base[b]):
            variants = sorted(by_base[base], key=lambda sc: -sc[1])
            canonical_surface, _ = variants[0]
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

def export_examples(examples, counts_by_base, k, out_path="acronyms_examples.jsonl"):
    with open(out_path, "w", encoding="utf-8") as w:
        for base in sorted(examples, key=lambda b: -counts_by_base[b]):
            w.write(json.dumps({
                "base_acronym": base,
                "total_count": counts_by_base[base],
                "examples": examples[base][:k]
            }, ensure_ascii=False) + "\n")

def main():
    ap = argparse.ArgumentParser(description="Extract Hebrew and Latin acronyms from text files")
    ap.add_argument("--input_dir", required=True, help="Directory containing .txt files")
    ap.add_argument("--k", type=int, default=5, help="Number of examples per acronym (default: 5)")
    ap.add_argument("--min_freq", type=int, default=2, help="Minimum frequency threshold (default: 2)")
    ap.add_argument("--output_dir", default=".", help="Output directory (default: current directory)")
    args = ap.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    files_seen, counts_by_base, counts_by_surface, examples, files_skipped = walk_dir(args.input_dir, args.k)

    if files_skipped:
        print(f"Warning: Skipped {len(files_skipped)} file(s) due to errors:", file=sys.stderr)
        for path, error in files_skipped:
            print(f"  {path}: {error}", file=sys.stderr)

    low = {b for b, c in counts_by_base.items() if c < args.min_freq}
    for b in low:
        counts_by_base.pop(b, None)
        examples.pop(b, None)
    counts_by_surface = Counter({k: v for k, v in counts_by_surface.items() if k[0] not in low})

    if not counts_by_base:
        print(f"No results found from {files_seen} files. Try lowering --min_freq or check your input files.")
        return

    grouped_path = os.path.join(args.output_dir, "acronyms_grouped.tsv")
    flat_path = os.path.join(args.output_dir, "acronyms.tsv")
    examples_path = os.path.join(args.output_dir, "acronyms_examples.jsonl")

    export_grouped(counts_by_base, counts_by_surface, grouped_path)
    export_flat(counts_by_base, counts_by_surface, flat_path)
    export_examples(examples, counts_by_base, args.k, examples_path)

    kept = sum(counts_by_base.values())
    print(f"Processed {files_seen} files | Found {len(counts_by_base)} acronyms | {kept} total occurrences")
    print(f"Output: {grouped_path}, {flat_path}, {examples_path}")

if __name__ == "__main__":
    main()
