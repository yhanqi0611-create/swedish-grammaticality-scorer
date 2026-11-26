"""20-sentence check: does one minimal edit lower the score?

Takes clean ("good") sentences from the official toy train, makes one edit each
(definite form or en/ett, the same site rules build_data.py uses for run 2), scores both
versions with a model, and reports the share where the edited one is lower.

    python sanity_check.py --model runs/02_graded_pairs_seed0/model \
        --output results/02_graded_pairs_seed0/sanity_check.json
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from build_data import apply_sites, edit_sites, tokenize
from predict import configure_threads, load_rows, score_texts

HERE = Path(__file__).resolve().parent
EDITS = ("definite", "en_ett")


def make_pairs(toy_train: Path, n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    good = [r for r in load_rows(str(toy_train)) if r.get("label") == "good"]
    rng.shuffle(good)
    pairs = []
    for row in good:
        sites = edit_sites(tokenize(row["text"]))
        # Alternate which edit type is tried first so both types are represented.
        order = EDITS if len(pairs) % 2 == 0 else EDITS[::-1]
        for name in order:
            options = [s for s in sites if s.rule == name]
            edited = apply_sites(row["text"], [rng.choice(options)]) if options else None
            if edited is not None:
                pairs.append({"id": row["id"], "edit": name, "original": row["text"], "edited": edited})
                break
        if len(pairs) >= n:
            break
    return pairs


def main() -> None:
    p = argparse.ArgumentParser(description="Minimal-edit sanity check on toy-train sentences.")
    p.add_argument("--model", required=True, help="model directory or Hub id")
    p.add_argument("--toy_train", type=Path, default=HERE.parent / "repo" / "data" / "train.jsonl")
    p.add_argument("--output", type=Path, required=True, help="JSON file for the pairs and result")
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max_length", type=int, default=256)
    args = p.parse_args()

    pairs = make_pairs(args.toy_train, args.n, args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    configure_threads(device, 4)
    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=False)
    model = AutoModelForSequenceClassification.from_pretrained(args.model).to(device)
    texts = [x for pair in pairs for x in (pair["original"], pair["edited"])]
    scores = score_texts(texts, tokenizer, model, device, 32, args.max_length)

    lower = 0
    for i, pair in enumerate(pairs):
        pair["score_original"], pair["score_edited"] = scores[2 * i], scores[2 * i + 1]
        pair["edited_lower"] = pair["score_edited"] < pair["score_original"]
        lower += pair["edited_lower"]
        mark = "ok  " if pair["edited_lower"] else "FAIL"
        print(f"{mark} {pair['score_original']:.3f} -> {pair['score_edited']:.3f} [{pair['edit']}]")
        print(f"     {pair['original']}\n     {pair['edited']}")
    result = {"n": len(pairs), "edited_lower": lower, "fraction_edited_lower": lower / max(len(pairs), 1), "pairs": pairs}
    print(f"\nEdited version scored lower in {lower}/{len(pairs)} pairs")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
