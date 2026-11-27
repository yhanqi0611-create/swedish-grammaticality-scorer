# Swedish grammaticality scorer

Fine-tune of [`KBLab/bert-base-swedish-cased`](https://huggingface.co/KBLab/bert-base-swedish-cased) that scores Swedish grammatical correctness on a 0–1 scale (higher is more grammatical). Training uses MSE between `sigmoid(logit)` and the target; inference applies the same transform and clips to \([0, 1]\).

This repository is the code for an AI Sweden master's-thesis assignment. The **submitted model is run 2**. Run 3 is an ablation and is not submitted.

| | ID |
|---|---|
| Hugging Face model | [`yahuqiao/swedish-grammaticality-kbbert`](https://huggingface.co/yahuqiao/swedish-grammaticality-kbbert) |
| Hugging Face dataset | [`yahuqiao/swedish-grammaticality-train`](https://huggingface.co/datasets/yahuqiao/swedish-grammaticality-train) |
| GitHub account | `yhanqi0611-create` (this folder is a local repo only; it has not been pushed) |

The published model has **124,691,713** parameters, under the 1.3B limit.

## Quick start

Install [PyTorch](https://pytorch.org/get-started/locally/) first, then the pinned dependencies. Do not put `torch` in `requirements.txt`: a pin there can overwrite a CUDA wheel with the wrong build.

```bash
# CPU-only (inference):
pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cpu

# CUDA 12.6 (typical Colab / driver ≥ 12.6):
# pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126

# CUDA 13.0 (the Colab T4 run used 2.14.1+cu130):
# pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130

pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

Score a JSONL file of `{"id": ..., "text": "..."}` lines. `predict.py` loads the published Hub model by default (`MODEL_ID = "yahuqiao/swedish-grammaticality-kbbert"`):

```bash
python predict.py --input test.jsonl --output scores.jsonl
```

Each output line is `{"id": ..., "score": <float between 0 and 1>}`. To use a local folder instead, pass `--model ./model`.

To time the official interface, clone the [starter repository](https://github.com/nicher92/swedish_correctness_classifier) and run its unmodified `evaluate.py`:

```bash
python /path/to/starter/evaluate.py \
  --repo . \
  --input /path/to/starter/data/test.jsonl \
  --labels /path/to/starter/data/test_labels.jsonl \
  --output scores.jsonl
```

## Results

The submitted model is run 2 (`02_graded_pairs_seed0`, seed 0). Checkpoint selection is by **MSE on the official toy train** (478 rows, used as `val.jsonl`). The toy test and the held-out dev pairs were not used to pick the checkpoint.

Best validation MSE: **0.0274** at epoch 2.59 (training-log value 0.027426457032561302). Training took **573.2 s** on a Colab Tesla T4 (CUDA 13.0, PyTorch 2.14.1+cu130, fp16, batch size 16, learning rate 2e-5, 3 epochs, max length 256).

Official starter `evaluate.py` on the 120-example toy test (timing includes model loading):

| Hardware | Spearman | ROC-AUC | Time (s) | Samples/min |
|---|---:|---:|---:|---:|
| Colab Tesla T4 | 0.842 | 0.976 | 28.5 | 253 |
| Colab CPU (Intel Xeon @ 2.00 GHz, 2 visible cores; `predict.py` uses 4 threads) | 0.842 | 0.976 | 46.8 | 154 |
| 8-core Intel Xeon VM, model loaded from the Hub after a fresh cache | 0.842 | 0.976 | 14.6 | 493 |

Held-out dev pairs (1,563 rows, 556 groups), measured after selection:

| Metric | Value |
|---|---|
| Pair win rate | 94.3% (950 / 1,007) |
| DaLAJ incorrect vs correct twin | 91.3% (556 / 609) |
| ScaLA-sv | 97.3% (142 / 146) |
| Synthetic edit vs its base | 100% (252 / 252) |
| Mean score by error count (0 / 1 / 2 / 3) | 0.8557 / 0.4941 / 0.246 / 0.1603 |

### Ablation: run 3

Run 3 (`03_graded_subneg_seed0`) uses the same hyperparameters and seed, and adds one synthetic rule behind `--subclause_negation` (in a subordinate clause, a clause adverb *inte* / *aldrig* / *alltid* before a finite verb is moved after it). Dev groups are taken from run 2 (`--dev_groups_from`) so the comparison is on the same sentences. The rule was motivated by a toy-test error, so the toy-test comparison is optimistic for that error type.

Run 3 is reported only as an ablation: validation MSE was worse (**0.0306** at epoch 2.58 vs 0.0274), while toy-test and dev pair-win figures were close.

| | Run 2 (submitted) | Run 3 (ablation) |
|---|---:|---:|
| Train rows | 30,912 | 31,004 |
| Val MSE (toy train, selection criterion) | 0.0274 | 0.0306 |
| Toy-test Spearman / ROC-AUC | 0.842 / 0.976 | 0.839 / 0.981 |
| Toy-test speed, Colab T4 (samples/min) | 253 | 245 |
| Pair win rate on **run 2's** dev | 94.3% (950 / 1,007) | 95.0% (957 / 1,007) |
| Training time, Colab T4 (s) | 573.2 | 638.5 |

Rules that were considered and dropped, and the native-speaker check on two *alltid* items, are recorded in [`NOTES_dropped_rules.md`](NOTES_dropped_rules.md).

## Reproducing the data and the submitted model

All random seeds are **0**. Clone this repository and the official starter (needed for the toy train/test leak filter and for `val.jsonl`):

```bash
git clone https://github.com/nicher92/swedish_correctness_classifier.git starter
```

### Data (run 2)

```bash
python build_data.py \
  --target_scheme graded \
  --seed 0 \
  --target_size 40000 \
  --multi_edit_variants 3 \
  --dev_min_groups 10 \
  --definite_weight 0.25 \
  --output_dir data_02_graded \
  --toy_train starter/data/train.jsonl \
  --toy_test starter/data/test.jsonl
```

This should write 30,912 training rows and 1,563 dev-pair rows. Checksums of the run 2 files used for the submitted model:

| File | Rows | sha256 |
|---|---:|---|
| `train.jsonl` | 30,912 | `6e2cb86342dda8d41bb080d2937e43e60eed43db5e13fe33246ccc6043757914` |
| `dev_pairs.jsonl` | 1,563 | `cbdc0c5fe5203186b689f7d623be212881cdf860214f5d6d26ee3ae82ffa0ea6` |
| `val.jsonl` (copy of the official toy train) | 478 | `0e20e65ba1778ffe4860d4137bcbd6917fc1fbd43e389655b7b89328aa095d9f` |

`--subclause_negation` is off by default, so this command is the run 2 build. Once the dataset is on the Hub, you can also download `train.jsonl` and `dev_pairs.jsonl` from there; you will still need the official toy train as `val.jsonl` if you retrain.

### Training (run 2)

```bash
python train.py \
  --train_file data_02_graded/train.jsonl \
  --val_file data_02_graded/val.jsonl \
  --output_dir runs/02_graded_pairs_seed0/model \
  --checkpoint_dir runs/02_graded_pairs_seed0/checkpoints \
  --model_name KBLab/bert-base-swedish-cased \
  --max_length 256 --batch_size 16 --epochs 3 --lr 2e-5 \
  --precision fp16 --save_steps 1000 --seed 0
```

`train.py` writes the best-MSE checkpoint (validation MSE, `greater_is_better=False`) to `--output_dir`. On Colab, `colab_train.ipynb` runs the same config: set `RUN_NAME = "02_graded_pairs_seed0"` in the paths cell (the notebook file currently defaults to the run 3 name).

### Run 3 data (ablation only)

Build run 2's data first, then:

```bash
python build_data.py \
  --target_scheme graded \
  --seed 0 \
  --target_size 40000 \
  --multi_edit_variants 3 \
  --dev_min_groups 10 \
  --definite_weight 0.25 \
  --subclause_negation \
  --dev_groups_from data_02_graded/dev_pairs.jsonl \
  --output_dir data_03_subneg \
  --toy_train starter/data/train.jsonl \
  --toy_test starter/data/test.jsonl
```

Train with the same `train.py` flags, pointing at `data_03_subneg` and a new `--output_dir`.

### Held-out dev metrics

```bash
python predict.py --model yahuqiao/swedish-grammaticality-kbbert \
  --input data_02_graded/dev_pairs.jsonl --output dev_scores.jsonl
python extra_metrics.py --dev data_02_graded/dev_pairs.jsonl \
  --scores dev_scores.jsonl --output extra_metrics.json
```

`sanity_check.py` and `review_pairs.py` are optional checks (minimal definite / en-ett edits on clean toy-train sentences, and a stratified sample of DaLAJ paste-back pairs). The filled-in review of the 40 sampled pairs (seed 0, 32/40 judged acceptable as clean targets) is in [`docs/dalaj_pairs_review_40.md`](docs/dalaj_pairs_review_40.md).

## Training data in brief

Run 2 uses one graded scale for every source: correct 0.95, 1 error 0.40, 2 errors 0.20, 3 errors 0.10 (medians of the official toy-train bins).

- **DaLAJ-GED-Superlim 2.0** train (`sprakbanken-se/superlim-2`, config `dalaj-ged-superlim`): an incorrect sentence is kept only if pasting the annotated correction into the error span exactly matches an existing DaLAJ correct sentence. Punctuation errors are dropped.
- **Synthetic 1–3-error edits** of DaLAJ **COCTAILL** textbook sentences, with closed-list rules (definite form, en/ett, adjective agreement, weak adjective, modal + present, object pronoun after a preposition, V2 after a fronted adverbial).
- **ScaLA-sv** `full_train` (`mteb/scala_sv_classification`).

A group (hash of the correct sentence) is never split across train and dev. Two rows were dropped as exact normalized matches to official toy data. The published dataset is **CC BY-SA 4.0** (see the dataset card); do not upload `val.jsonl`.

## Licence

This repository's code is licensed under [Apache License 2.0](LICENSE). The base model is tagged CC0-1.0 on the Hub; the fine-tuned model is tagged Apache-2.0. Training data licences (DaLAJ CC BY 4.0; ScaLA-sv / UD Swedish-Talbanken CC BY-SA 4.0) are documented in the dataset card.

## Repository layout

```
.
├── predict.py              # submission interface (loads the Hub model by default)
├── train.py                # fine-tune; writes a Hub-ready model folder
├── build_data.py           # seeded dataset build (run 2 default; run 3 optional flags)
├── requirements.txt        # pinned versions (install torch separately)
├── colab_train.ipynb       # Colab T4 notebook (Drive paths, resume, run 1/2/3 configs)
├── extra_metrics.py        # pair win rate and error-count ordering on dev
├── sanity_check.py         # 20-sentence definite / en-ett check
├── review_pairs.py         # stratified sample of DaLAJ paste-back pairs
├── run_record.py           # writes config.json (hashes, hardware, code version)
├── NOTES_dropped_rules.md  # rejected rules, run 3 rule, native-speaker alltid note
├── LICENSE                 # Apache-2.0
└── README.md
```
