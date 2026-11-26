# Dropped synthetic corruption rules

These rules were removed from `build_data.py` after a **code review** of the first
solution draft (`/workspace/aisweden_task/REVIEW.md`, 20 Nov 2026). They were
**not** found by a training run, data build, or evaluation — none of those have
been executed in this environment.

The review inspected the operators against Swedish grammar and listed concrete
failures (including how often some of them fired on a 750-sentence sample). The
remaining operators only run on closed word lists or conservative function-word /
adjacent-content-word edits, and they reject output that equals the input or
contains broken tokens.

## Removed rules

### Tense / verb-form swaps (e.g. kan → kunde)

The old `corrupt_verb_form` table swapped finite and infinitive or past forms
(`är`/`vara`/`var`, `kan`/`kunde`, `har`/`hade`, …). A tense change is often
still grammatical: *kan* → *kunde* is a well-formed Swedish sentence, just in
another tense. These “poor” labels would have been wrong.

### Heuristic *-r* stripping on any *-ar*/*-er* word (vänner → vänne, efter → efte)

The same operator stripped a final *r* from any token of length ≥ 5 ending in
`-ar` or `-er`, intending to turn present tense into an infinitive-like form.
That hits ordinary nouns and prepositions: **vänner → vänne**, **efter → efte**.
The result is junk, not a plausible learner error.

### Treating “I går” as a verb (“I går” → “I gå”)

The verb table included `går`/`gå`/`gick`. In *I går* (“yesterday”) the second
token is not a verb, so the rule produced **I gå**. The review called this out
explicitly.

### Random preposition swaps (på → under bordet stays grammatical)

`corrupt_preposition` replaced any of a large preposition set with another at
random. Many swaps stay grammatical (**på**/**under**/**vid bordet**). The
review measured this rule firing on **84/750** sample sentences, so it would
have been a common source of mislabeled “poor” rows.

### Pronoun swaps (sina → deras can be fine)

`sin`/`sitt`/`sina`/`deras` and similar pronoun substitutions can remain
grammatical (*sina* → *deras* is often acceptable). The rule was dropped rather
than trying to encode binding constraints.

### V2 rule that assumes word 2 is the verb (“Redan 1990 var…” still V2)

`corrupt_v2_word_order` treated a fronted adverb as *Adverb + Verb + Subject*
and swapped tokens at `idx[1]` and `idx[2]`. That assumption is often false:
**“Redan 1990 var…” → “Redan var 1990…”** is still V2. The same function
returned early when the sentence had fewer than four words, so the planned
*inte*-movement branch was effectively dead. Reliable V2 detection needs a real
finite-verb check, which we did not add; the operator was removed instead.

### Definite-suffix edits on any ≥5-character word (nuförtiden → nuförtidet)

The old definite rule rewrote any long token ending in `-en`/`-et`/`-na`. That
includes adverbs and other non-nouns: **nuförtiden → nuförtidet**. Definite
edits now use an explicit indefinite/definite noun list only.

### Adjective ±*t* on non-adjectives (en chans → en chanst)

The old gender/agreement rule added or stripped *-t* on the word after *en*/*ett*
without checking that it was an adjective, producing forms like **en chans → en
chanst**. Agreement edits now run only on a closed adjective list.

### Compound split without a known boundary (Stockholm → Stoc kholm)

If no known prefix matched, the compound operator split at the midpoint of any
≥8-letter word, e.g. **Stockholm → Stoc kholm**. Mid-word fallback splits are
gone; the whole compound operator was removed.

### Detokenize quote spacing

The previous detokenizer could insert spaces around quotation marks. It was
replaced with a simpler join that only glues closing punctuation to the
preceding token. This was a review note, not something observed in a run.

## What remains (and the real-data path)

Kept, all with “output ≠ input” and no broken-token checks:

- *en*/*ett* swap only before a noun on the matching gender list
- adjective *-t* mismatch only for known adjectives after *en*/*ett*
- missing or doubled definite forms via an explicit pair list
- deletion of mid-sentence function words
- adjacent swap of two mid-sentence content words, skipping function words,
  short tokens, identical tokens, and sentence edges

Synthetic data is optional. **`--no_synthetic`** builds the training set from
DaLAJ-GED-Superlim 2.0 train + ScaLA-sv `full_train` only (recommended if you
do not want to inspect synthetic rows). Even with the narrower rules, spot-check
a sample if you leave synthetic data on.

## Re-added in a narrow form for run 2 (v6)

Two of the removed types came back for the graded synthetic data, but only in
patterns that are ungrammatical by construction:

- **Verb form:** only *modal + infinitive → modal + present* (`kan gå` → `kan går`),
  with both the modal and the infinitive on closed lists. No tense swaps, no
  suffix stripping.
- **V2:** only *fronted adverbial from a closed list (`Idag`, `Därför`, `I dag`, …)
  + finite verb from a closed list + subject pronoun*, which is then flipped
  (`Idag går jag` → `Idag jag går`). The old "word 2 is the verb" assumption is
  not used.

Run 2 uses only these two plus definite form, en/ett and adjective agreement.
Deletion and adjacent swap are not used for run 2 (ScaLA already has them).

## Multi-edit synthetic data (v6, before run 2)

To get more 2- and 3-error versions, run 2 no longer applies whole-sentence
rules one after another. Each rule now lists every *site* where it can make one
error; a 2- or 3-error version combines sites whose token positions (including
the words a rule reads, e.g. the article before an adjective) are disjoint, so
no span is edited twice. Sentences are rebuilt from the original character
offsets, so the detokenizer no longer adds spaces (e.g. `1800-talet` stays
intact).

Changes made at the same time, for correctness:

- **Definite stripping** (`boken` → `bok`) now only fires after `den`/`det`/`denna`/`detta`
  (optionally with a weak adjective in between). Elsewhere the bare form is often
  fine (`på landet` → `på land`, `vattnet` → `vatten`).
- **Hyphenated words are skipped** by every rule. In `blir en-ord eller ett-ord`
  the en/ett rule changed `ett-ord` to `en-ord`, which edits a grammar term, not
  the grammar, so the row got one error label too many. Any site touching a token
  next to `-` is dropped (this also keeps `1800-talet` out of all edits).

Two small new closed-list rules (graded data only):

- **Weak adjective after a definite determiner or possessive:** `den stora bilen` →
  `den stor bilen`, `min nya bil` → `min ny bil`. Uses the adjective list above;
  `blå` is skipped because its weak and strong forms are identical.
- **Object pronoun → subject form after a preposition:** `med mig` → `med jag`,
  only for `mig`, `dig`, `henne`, `oss`. Left out: `honom` → `han` (object *han* is
  accepted in informal Swedish), `dem` → `de` (`till de flesta` is fine), and
  prepositions that can also be conjunctions (`för`, `om`, `efter`).


## Definite rule in multi-edit versions (v6, after the 20-row spot check)

A 20-row spot check of `synthetic_edit` training rows (seed 0) found the
`definite` rule (indefinite article + definite noun, e.g. *en vägen*) in 13/20
rows, in all six 3-error rows, and twice in the same sentence in five rows. The
0.20/0.10 tiers risked becoming a count of that one rule.

Two changes, **2- and 3-error versions only** (1-error versions are unchanged):

- A single 2- or 3-error version may use the `definite` rule at most once.
- When the sites for a 2- or 3-error version are chosen, a definite site is
  entered into a weighted shuffle with relative weight `--definite_weight`
  (default 0.25); every other rule has weight 1. The shuffle uses the
  Efraimidis–Spirakis keys `rng.random() ** (1 / weight)`, so a definite site
  is four times less likely to be tried early. A weight of 0 puts definite
  sites last, but they can still fill a version if other sites are not enough.

## Run 3 (v7): subordinate-clause negation

- Added one synthetic rule behind `--subclause_negation`: in a subordinate clause, a clause adverb (inte, aldrig, alltid) before the finite verb is moved after it ("eftersom jag inte har tid" -> "eftersom jag har inte tid"; "som inte har" -> "som har inte"). Triggers: eftersom, om, när, medan, innan, fast, ifall, trots att, därför att + subject pronoun, or subject som. The verb list is the existing V2 list; no verb was added from the toy-test errors.
- First draft also fired after a bare att; dropped after review, since main-clause order in att-clauses ("han sa att han kunde inte komma") is widely accepted, and spot checks showed such sentences being labelled as errors. för and så are coordinating and were never triggers. The final rule makes 81 edits.
- The rule was motivated by a toy-test error (id 30, "…eftersom jag mådde inte bra"), so run 3's toy-test score is optimistic for that error type; runs 2 and 3 are compared on the held-out dev pairs.
- A new rule shifts the random stream and would reshuffle the dev split, so run 3 reuses run 2's dev groups (`--dev_groups_from`). None of run 2's dev rows are in run 3's training data.
- With both options off, v7 rebuilds run 2's data byte for byte (train sha 6e2cb863…).
- Native-speaker check on two spot-check items: both preferred the original order (`som alltid var`, `alltid kan nå`). Misplaced alltid is therefore labelled an error by native preference; it is less clear-cut than misplaced inte.
