"""Dump a stratified sample of DaLAJ pasted-back pairs for manual review.

    python review_pairs.py --pairs data_02_graded/dalaj_pairs.jsonl \
        --output results/02_graded_pairs_seed0/dalaj_pairs_review.md

Strata: M (morphology), S (word order), O (orthography), L (lexical), --per_category
pairs each (default 10, so 40 in total). Only *pure* single-label pairs are
sampled: error_label exactly 'M', 'S', 'O' or 'L'. Multi-label pairs such as
'L, S' are never sampled, so each reviewed pair tests one category. If a stratum
has fewer pairs than requested, all of them are taken. Sampling is seeded.

Fill in the "ok?" field by hand: would a reader take the corrected sentence as
fluent Swedish? Failures go into the paper's Limitations. If pure-L pairs often
read badly, rebuild with build_data.py --drop_pure_lexical.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

STRATA = {"M": "morphology", "S": "word order", "O": "orthography", "L": "lexical"}


def pure_category(error_label: str) -> str | None:
    cats = [c.strip() for c in (error_label or "").split(",") if c.strip()]
    return cats[0] if len(cats) == 1 and cats[0] in STRATA else None


def main() -> None:
    p = argparse.ArgumentParser(description="Stratified sample of DaLAJ paste-back pairs for manual review.")
    p.add_argument("--pairs", type=Path, required=True, help="dalaj_pairs.jsonl from build_data.py")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--per_category", type=int, default=10)
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    pairs = [json.loads(line) for line in args.pairs.open(encoding="utf-8") if line.strip()]
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for pair in pairs:
        cat = pure_category(pair["error_label"])
        if cat:
            by_cat[cat].append(pair)
    n_multi = len(pairs) - sum(len(v) for v in by_cat.values())

    rng = random.Random(args.seed)
    sample = []
    for cat in STRATA:
        pool = by_cat.get(cat, [])
        sample += [(cat, x) for x in rng.sample(pool, min(args.per_category, len(pool)))]

    counts = ", ".join(f"{c} ({STRATA[c]}) {len(by_cat.get(c, []))}" for c in STRATA)
    lines = [
        f"# DaLAJ paste-back review: {len(sample)} pairs, {args.per_category} per category, seed {args.seed}",
        "",
        f"Pairs available in `{args.pairs.name}`: {len(pairs)} total. Pure single-label: {counts}.",
        f"Multi-label or other pairs (not sampled): {n_multi}.",
        "",
        "Question for each pair: would a reader take the corrected sentence as fluent Swedish?",
        "Write ok / not ok (and a short reason) after 'ok?'.",
        "",
    ]
    for i, (cat, pair) in enumerate(sample, 1):
        lines += [
            f"## {i}. [{cat}] row {pair['dalaj_row']}  error_label={pair['error_label']!r}",
            f"- span [{pair['start']}, {pair['stop']}): {pair['incorrect_span']!r} -> {pair['correction']!r}",
            f"- original : {pair['incorrect']}",
            f"- corrected: {pair['correct']}",
            "- ok?      : ",
            "",
        ]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {len(sample)} pairs to {args.output} ({counts}; multi/other {n_multi})")


if __name__ == "__main__":
    main()
