"""Fine-tune a Swedish encoder as a 0–1 grammaticality regressor.

Saves a Hugging Face model + tokenizer. Inference (see predict.py) applies
sigmoid to the single logit and clips to [0, 1]. Training uses the same
transform: MSE(sigmoid(logit), score).

The final Hugging Face model and tokenizer are written to ``--output_dir``.
Intermediate Trainer checkpoints go to ``--checkpoint_dir`` (default:
``<output_dir>/../checkpoints``), so the model folder stays upload-ready.
Point both at Drive (Colab) so they survive a disconnect, and pass
``--resume`` to continue from the latest checkpoint. Use ``--save_steps N``
to save every N optimizer steps; the default is once per epoch.
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    DataCollatorWithPadding,
    Trainer,
    TrainingArguments,
    set_seed,
)

from run_record import code_version, hardware_info, sha256_file


def set_all_seeds(seed: int) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    try:
        torch.use_deterministic_algorithms(True, warn_only=True)
    except TypeError:
        # Older torch: skip rather than crash on non-deterministic CUDA ops.
        pass
    set_seed(seed)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        raise SystemExit(f"No rows in {path}")
    for i, row in enumerate(rows):
        if "text" not in row or "score" not in row:
            raise SystemExit(f"{path} line {i + 1} must have 'text' and 'score'")
    return rows


class ScoreDataset(Dataset):
    def __init__(self, rows: list[dict], tokenizer, max_length: int) -> None:
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, i: int) -> dict:
        row = self.rows[i]
        enc = self.tokenizer(
            row["text"],
            truncation=True,
            max_length=self.max_length,
        )
        enc["labels"] = float(row["score"])
        return enc


class SigmoidMseTrainer(Trainer):
    """MSE on sigmoid(logit) vs a 0–1 score. **kwargs keeps transformers 4.x happy."""

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        labels = inputs.pop("labels")
        outputs = model(**inputs)
        pred = torch.sigmoid(outputs.logits.view(-1))
        loss = F.mse_loss(pred, labels.float().view(-1))
        return (loss, outputs) if return_outputs else loss


def compute_metrics(eval_pred):
    logits, labels = eval_pred
    logits = np.asarray(logits).reshape(-1)
    labels = np.asarray(labels).reshape(-1)
    preds = 1.0 / (1.0 + np.exp(-np.clip(logits, -30, 30)))
    preds = np.clip(preds, 0.0, 1.0)
    metrics = {
        "mse": float(np.mean((preds - labels) ** 2)),
        "mae": float(np.mean(np.abs(preds - labels))),
    }
    try:
        from scipy.stats import spearmanr
        from sklearn.metrics import roc_auc_score

        rho = spearmanr(labels, preds).correlation
        if rho == rho:
            metrics["spearman"] = float(rho)
        # AUC on a mid-point split of the score (toy labels are bimodal)
        y = (labels >= 0.7).astype(int)
        if y.min() != y.max():
            metrics["roc_auc"] = float(roc_auc_score(y, preds))
    except Exception:
        pass
    return metrics


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Fine-tune a 0–1 Swedish grammaticality regressor.")
    p.add_argument("--train_file", type=Path, default=Path("data/train.jsonl"))
    p.add_argument("--val_file", type=Path, default=Path("data/val.jsonl"))
    p.add_argument("--output_dir", type=Path, default=Path("./model"))
    p.add_argument(
        "--checkpoint_dir",
        type=Path,
        default=None,
        help="Directory for intermediate Trainer checkpoints (not the final model). "
        "Default: <output_dir>/../checkpoints, so they stay outside the model folder.",
    )
    p.add_argument("--model_name", default="KBLab/bert-base-swedish-cased")
    p.add_argument("--max_length", type=int, default=256)
    p.add_argument("--batch_size", type=int, default=16)
    p.add_argument("--eval_batch_size", type=int, default=32)
    p.add_argument("--grad_accum", type=int, default=1)
    p.add_argument("--epochs", type=float, default=3.0)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--weight_decay", type=float, default=0.01)
    p.add_argument("--warmup_ratio", type=float, default=0.06)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--precision",
        choices=("auto", "fp16", "bf16", "fp32"),
        default="auto",
        help="auto: bf16 if the GPU supports it, else fp16 on CUDA, else fp32.",
    )
    p.add_argument("--logging_steps", type=int, default=50)
    p.add_argument("--dataloader_workers", type=int, default=0, help="0 is more deterministic.")
    p.add_argument(
        "--max_steps",
        type=int,
        default=-1,
        help="If >0, train for this many optimizer steps instead of a full epoch schedule.",
    )
    p.add_argument(
        "--save_steps",
        type=int,
        default=0,
        help="If >0, save a checkpoint every N optimizer steps (recommended on Colab / Drive). "
        "0 keeps epoch-based saving.",
    )
    p.add_argument(
        "--resume",
        action="store_true",
        default=False,
        help="Resume from the latest checkpoint under --checkpoint_dir. "
        "If none is present, start from scratch. Point --checkpoint_dir at Drive so "
        "checkpoints survive a Colab disconnect.",
    )
    p.add_argument(
        "--resume_from_checkpoint",
        default="",
        help="Explicit checkpoint directory. Implies --resume.",
    )
    return p.parse_args()


def choose_precision(name: str) -> tuple[bool, bool]:
    if name == "fp32":
        return False, False
    if name == "fp16":
        return True, False
    if name == "bf16":
        return False, True
    if torch.cuda.is_available():
        if torch.cuda.is_bf16_supported():
            return False, True
        return True, False
    return False, False


def latest_checkpoint(ckpt_root: Path) -> Path | None:
    ckpts = [p for p in ckpt_root.glob("checkpoint-*") if p.is_dir()]
    if not ckpts:
        return None

    def step_num(path: Path) -> int:
        try:
            return int(path.name.split("-")[-1])
        except ValueError:
            return -1

    return max(ckpts, key=step_num)


def resolve_resume(args) -> str | None:
    """Return a checkpoint path, or None to start from scratch."""
    if args.resume_from_checkpoint:
        path = Path(args.resume_from_checkpoint)
        if not path.exists():
            raise SystemExit(f"--resume_from_checkpoint not found: {path}")
        return str(path)
    if not args.resume:
        return None
    found = latest_checkpoint(args.checkpoint_dir)
    if found is None:
        print(
            f"No checkpoint under {args.checkpoint_dir}; starting from scratch.",
            flush=True,
        )
        return None
    print(f"Resuming from {found}", flush=True)
    return str(found)


def main() -> None:
    args = parse_args()
    set_all_seeds(args.seed)

    train_rows = load_jsonl(args.train_file)
    val_rows = load_jsonl(args.val_file)

    # use_fast=False: older KB-BERT docs warn that the fast tokenizer can drop å/ä/ö.
    tokenizer = AutoTokenizer.from_pretrained(args.model_name, use_fast=False)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model_name,
        num_labels=1,
        problem_type="regression",
    )

    fp16, bf16 = choose_precision(args.precision)
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.checkpoint_dir is None:
        args.checkpoint_dir = args.output_dir.parent / "checkpoints"
    args.checkpoint_dir = args.checkpoint_dir.resolve()
    if args.checkpoint_dir == args.output_dir or args.output_dir in args.checkpoint_dir.parents:
        # Keep checkpoints out of the final model folder (HF upload should be model-only).
        raise SystemExit(
            f"--checkpoint_dir {args.checkpoint_dir} must not be inside --output_dir {args.output_dir}."
        )
    args.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir = args.checkpoint_dir

    use_max_steps = args.max_steps is not None and args.max_steps > 0
    use_save_steps = args.save_steps is not None and args.save_steps > 0

    if use_max_steps:
        # Short / debug runs may not finish an epoch, so skip epoch-based
        # eval and load_best_model_at_end (those require a completed eval).
        eval_strategy = "no"
        save_strategy = "steps" if use_save_steps else "no"
        load_best = False
        eval_steps = args.save_steps if use_save_steps else 500
        save_steps = args.save_steps if use_save_steps else 500
    elif use_save_steps:
        eval_strategy = "steps"
        save_strategy = "steps"
        load_best = True
        eval_steps = args.save_steps
        save_steps = args.save_steps
    else:
        eval_strategy = "epoch"
        save_strategy = "epoch"
        load_best = True
        eval_steps = 500
        save_steps = 500

    training_args = TrainingArguments(
        output_dir=str(ckpt_dir),
        overwrite_output_dir=not (args.resume or args.resume_from_checkpoint),
        num_train_epochs=args.epochs,
        max_steps=args.max_steps if use_max_steps else -1,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.eval_batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        weight_decay=args.weight_decay,
        warmup_ratio=args.warmup_ratio,
        eval_strategy=eval_strategy,
        eval_steps=eval_steps,
        save_strategy=save_strategy,
        save_steps=save_steps,
        load_best_model_at_end=load_best,
        metric_for_best_model="mse",
        greater_is_better=False,
        seed=args.seed,
        data_seed=args.seed,
        fp16=fp16,
        bf16=bf16,
        logging_steps=args.logging_steps,
        report_to=[],
        dataloader_num_workers=args.dataloader_workers,
        dataloader_pin_memory=torch.cuda.is_available(),
        save_total_limit=2,
    )

    trainer = SigmoidMseTrainer(
        model=model,
        args=training_args,
        train_dataset=ScoreDataset(train_rows, tokenizer, args.max_length),
        eval_dataset=ScoreDataset(val_rows, tokenizer, args.max_length),
        data_collator=DataCollatorWithPadding(tokenizer),
        compute_metrics=compute_metrics,
        processing_class=tokenizer,
    )

    resume_from = resolve_resume(args)
    trainer.train(resume_from_checkpoint=resume_from)
    trainer.save_model(str(args.output_dir))
    tokenizer.save_pretrained(str(args.output_dir))

    meta = {
        "base_model": args.model_name,
        "seed": args.seed,
        "max_length": args.max_length,
        "train_file": str(args.train_file),
        "val_file": str(args.val_file),
        "n_train": len(train_rows),
        "n_val": len(val_rows),
        "epochs": args.epochs,
        "max_steps": args.max_steps,
        "lr": args.lr,
        "batch_size": args.batch_size,
        "grad_accum": args.grad_accum,
        "precision": args.precision,
        "resolved_fp16": fp16,
        "resolved_bf16": bf16,
        "save_steps": args.save_steps,
        "checkpoint_dir": str(args.checkpoint_dir),
        "resumed_from": resume_from,
        "train_file_sha256": sha256_file(args.train_file),
        "code_version": code_version(),
        "hardware": hardware_info(),
        "loss": "mse(sigmoid(logit), score)",
        "inference": "score = clip(sigmoid(logit), 0, 1)",
    }
    (args.output_dir / "training_meta.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Saved Hugging Face model and tokenizer to {args.output_dir}")


if __name__ == "__main__":
    main()
