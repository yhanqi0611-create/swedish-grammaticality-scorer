"""Score Swedish texts for grammatical correctness (0 = poor, 1 = good).

Organizer interface (evaluate.py only passes --input and --output):

    python predict.py --input test.jsonl --output scores.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# ---------------------------------------------------------------------------
# BEFORE SUBMISSION: replace this constant with your published Hub model ID,
# e.g. "your-username/swedish-grammaticality-scorer".
# evaluate.py passes only --input and --output, so organizers will load
# whatever this constant (or the ./model fallback) points to.
# ---------------------------------------------------------------------------
MODEL_ID = "yahuqiao/swedish-grammaticality-kbbert"
PLACEHOLDER_ID = "YOUR_HF_MODEL_ID"

# Fixed CPU thread count so samples/min is stable across machines.
CPU_THREADS = 4


def resolve_model_id(cli_value: str) -> str:
    if cli_value and cli_value != PLACEHOLDER_ID:
        return cli_value
    if MODEL_ID != PLACEHOLDER_ID:
        return MODEL_ID
    local = Path("./model")
    if local.exists():
        return str(local)
    raise SystemExit(
        "No model specified. Before submission, set MODEL_ID in predict.py to "
        "your published Hugging Face model ID (evaluate.py does not pass --model). "
        "For local runs, pass --model ./model or train first so ./model exists."
    )


def load_rows(path: str) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def configure_threads(device: torch.device, n_threads: int) -> None:
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    if device.type == "cpu":
        torch.set_num_threads(n_threads)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass


@torch.inference_mode()
def score_texts(
    texts: list[str],
    tokenizer,
    model,
    device: torch.device,
    batch_size: int,
    max_length: int,
) -> list[float]:
    """Batched inference, padded after sorting by character length."""
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    scores = [0.0] * len(texts)
    model.eval()
    use_amp = device.type == "cuda"
    for start in range(0, len(order), batch_size):
        idx = order[start : start + batch_size]
        batch = [texts[i] for i in idx]
        enc = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        enc = {k: v.to(device) for k, v in enc.items()}
        ctx = torch.autocast(device_type=device.type, enabled=use_amp)
        with ctx:
            logits = model(**enc).logits.float().view(-1)
        probs = torch.sigmoid(logits).clamp(0.0, 1.0).tolist()
        for i, s in zip(idx, probs):
            scores[i] = float(s)
    return scores


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Score Swedish texts for grammatical correctness (0 = poor, 1 = good)."
    )
    parser.add_argument("--input", required=True, help="JSONL with one {'id', 'text'} per line")
    parser.add_argument("--output", required=True, help="JSONL to write one {'id', 'score'} per line")
    parser.add_argument(
        "--model",
        default=MODEL_ID,
        help="Hugging Face model ID or local path. Default is MODEL_ID; "
        "falls back to ./model if the placeholder is still set and that directory exists.",
    )
    parser.add_argument("--batch_size", type=int, default=32)
    parser.add_argument("--max_length", type=int, default=256)
    parser.add_argument("--cpu_threads", type=int, default=CPU_THREADS)
    args = parser.parse_args()

    model_id = resolve_model_id(args.model)
    rows = load_rows(args.input)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    configure_threads(device, args.cpu_threads)

    # use_fast=False: older KB-BERT docs warn that the fast tokenizer can drop å/ä/ö.
    tokenizer = AutoTokenizer.from_pretrained(model_id, use_fast=False)
    model = AutoModelForSequenceClassification.from_pretrained(model_id)
    model.to(device)

    scores = score_texts(
        [r["text"] for r in rows],
        tokenizer,
        model,
        device,
        args.batch_size,
        args.max_length,
    )

    with open(args.output, "w", encoding="utf-8") as f:
        for row, score in zip(rows, scores):
            f.write(json.dumps({"id": row["id"], "score": score}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
