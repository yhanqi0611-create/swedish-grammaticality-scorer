"""Pair win rate and error-count ordering on the held-out same-sentence dev set.

    python predict.py --model MODEL --input data/dev_pairs.jsonl --output dev_scores.jsonl
    python extra_metrics.py --dev data/dev_pairs.jsonl --scores dev_scores.jsonl \
        --output results/<RUN_NAME>/extra_metrics.json

Metrics (groups come from build_data.py; one group = one correct sentence and
its corrupted versions):
  * pair_win_rate: share of (correct, corrupted twin) pairs where the correct
    version scores strictly higher; ties are counted separately. Also split by
    the corrupted row's source (DaLAJ pair, synthetic edit, ScaLA).
  * one_vs_three (and one_vs_two): share of groups with both a 1-error and a
    3-error version where the mean 1-error score is strictly higher.
  * mean_score_by_n_errors.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]


def compare(pairs: list[tuple[float, float]]) -> dict:
    wins = sum(a > b for a, b in pairs)
    ties = sum(a == b for a, b in pairs)
    return {"n": len(pairs), "wins": wins, "ties": ties, "rate": wins / len(pairs) if pairs else None}


def compute(dev: list[dict], scores: dict) -> dict:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in dev:
        groups[row["group"]].append({**row, "pred": scores[row["id"]]})

    win_pairs, one_two, one_three = [], [], []
    win_by_source: dict[str, list[tuple[float, float]]] = defaultdict(list)
    by_n: dict[int, list[float]] = defaultdict(list)
    for members in groups.values():
        for m in members:
            by_n[m["n_errors"]].append(m["pred"])
        clean = [m["pred"] for m in members if m["n_errors"] == 0]
        if clean:
            for m in members:
                if m["n_errors"] > 0:
                    win_pairs.append((clean[0], m["pred"]))
                    win_by_source[m.get("source", "?")].append((clean[0], m["pred"]))
        ones = [m["pred"] for m in members if m["n_errors"] == 1]
        twos = [m["pred"] for m in members if m["n_errors"] == 2]
        threes = [m["pred"] for m in members if m["n_errors"] == 3]
        # Compare group means, since a DaLAJ group can hold several 1-error sentences.
        if ones and twos:
            one_two.append((mean(ones), mean(twos)))
        if ones and threes:
            one_three.append((mean(ones), mean(threes)))

    return {
        "n_rows": len(dev),
        "n_groups": len(groups),
        "pair_win_rate": compare(win_pairs),
        "pair_win_rate_by_source": {k: compare(v) for k, v in sorted(win_by_source.items())},
        "one_vs_two": compare(one_two),
        "one_vs_three": compare(one_three),
        "mean_score_by_n_errors": {str(k): round(mean(v), 4) for k, v in sorted(by_n.items())},
        "count_by_n_errors": {str(k): len(v) for k, v in sorted(by_n.items())},
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Pair win rate and 1-vs-3-error ordering.")
    p.add_argument("--dev", type=Path, required=True, help="dev_pairs.jsonl (with group, n_errors)")
    p.add_argument("--scores", type=Path, required=True, help="predict.py output for --dev")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()

    dev = load_jsonl(args.dev)
    scores = {r["id"]: r["score"] for r in load_jsonl(args.scores)}
    missing = [r["id"] for r in dev if r["id"] not in scores]
    if missing:
        raise SystemExit(f"{len(missing)} dev ids have no score, e.g. {missing[:3]}")
    result = compute(dev, scores)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
