"""Build a Swedish grammaticality training set (0–1 scores).

Two target schemes, never mixed in one training set:

  * --target_scheme graded (run 2, default): correct 0.95, 1 error 0.40,
    2 errors 0.20, 3 errors 0.10 (toy-train bin medians).
      - DaLAJ-GED-Superlim 2.0 train (sprakbanken-se/superlim-2,
        config dalaj-ged-superlim, CC BY 4.0): each incorrect sentence is
        paired with its existing correct twin by pasting the correction from
        meta back into meta.error_span (exact match required, punctuation
        errors dropped).
      - Synthetic 1–3 same-sentence edits on DaLAJ COCTAILL (textbook)
        correct sentences only (closed-list rules). SweLL enters only via the
        filtered pairs. --drop_pure_lexical also drops pure 'L' pairs.
      - ScaLA-sv full_train (mteb/scala_sv_classification).
    Groups (hash of the correct sentence) never straddle train and
    dev_pairs.jsonl.
  * --target_scheme binary (run 1, v5 behaviour): every DaLAJ 2.0 and ScaLA
    row, correct 0.95 / incorrect 0.40, optional Wikipedia corruptions.

The official 120-row toy test is never used as training data. Any row whose
*normalized text* matches a toy-test (or toy-train) text is dropped. Toy train
is written only to val.jsonl.

Pushing to the Hub is off unless you pass --push_to_hub. The published
combination is CC BY-SA 4.0 pending confirmation of the ScaLA licence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

# --- Closed lists used by the conservative corruption rules ----------------

# Common-gender nouns that take "en" (and definite -en / -n forms below).
EN_NOUNS = {
    "bok", "bil", "dag", "man", "kvinna", "flicka", "pojke", "stad", "gata",
    "skola", "lärare", "student", "vän", "familj", "mamma", "pappa", "bror",
    "syster", "tid", "vecka", "månad", "minut", "fråga", "mening", "historia",
    "tidning", "artikel", "film", "sång", "hund", "katt", "häst", "fågel",
    "fisk", "stol", "säng", "dörr", "vägg", "lampa", "jacka", "tröja",
    "skjorta", "väska", "klocka", "telefon", "dator", "sida", "värld",
    "regering", "kommun", "lag", "rätt", "känsla", "tanke", "idé", "resa",
    "semester", "affär", "butik", "restaurang", "lägenhet", "våning",
    "trädgård", "park", "skog", "sjö", "flod", "bro", "väg", "plats", "sak",
    "chans", "färg", "kyrka", "ö", "natt", "morgon", "kväll", "stund",
    "lektion", "kurs", "uppgift", "rapport", "tidpunkt", "orsak", "följd",
    "lösning", "metod", "regel", "lagstiftning", "politik", "kultur",
    "befolkning", "grupp", "förening", "organisation", "myndighet",
    "polisen", "pension", "inkomst", "avgift", "skatt", "lön", "tjänst",
}

# Neuter nouns that take "ett".
ETT_NOUNS = {
    "hus", "barn", "bord", "fönster", "brev", "år", "land", "språk", "namn",
    "rum", "kök", "golv", "tak", "träd", "äpple", "arbete", "problem",
    "exempel", "nummer", "system", "program", "företag", "universitet",
    "bibliotek", "museum", "sjukhus", "centrum", "område", "samhälle",
    "beslut", "förslag", "samtal", "möte", "kaffe", "vatten", "vin", "bröd",
    "kött", "liv", "ljus", "väder", "regn", "snö", "tåg", "flyg", "öga",
    "öra", "huvud", "hjärta", "ansikte", "fall", "sätt", "ämne", "intresse",
    "behov", "krav", "stöd", "ansvar", "avtal", "villkor", "pris", "värde",
    "antal", "resultat", "skäl", "mål", "medel", "verktyg", "nätverk",
    "projekt", "kapitel", "stycke", "ord", "begrepp", "perspektiv",
}

# (indefinite, definite) pairs only — no heuristic suffix stripping.
DEFINITE_PAIRS = {
    "bok": "boken", "bil": "bilen", "dag": "dagen", "man": "mannen",
    "kvinna": "kvinnan", "flicka": "flickan", "pojke": "pojken",
    "stad": "staden", "gata": "gatan", "skola": "skolan", "vän": "vännen",
    "familj": "familjen", "tid": "tiden", "vecka": "veckan", "fråga": "frågan",
    "tidning": "tidningen", "artikel": "artikeln", "film": "filmen",
    "hund": "hunden", "katt": "katten", "stol": "stolen", "säng": "sängen",
    "dörr": "dörren", "vägg": "väggen", "sida": "sidan", "värld": "världen",
    "resa": "resan", "lägenhet": "lägenheten", "plats": "platsen",
    "chans": "chansen", "natt": "natten", "morgon": "morgonen",
    "lektion": "lektionen", "kurs": "kursen", "grupp": "gruppen",
    "lag": "lagen", "väg": "vägen", "bro": "bron", "skog": "skogen",
    "hus": "huset", "barn": "barnet", "bord": "bordet", "fönster": "fönstret",
    "brev": "brevet", "år": "året", "land": "landet", "språk": "språket",
    "namn": "namnet", "rum": "rummet", "kök": "köket", "golv": "golvet",
    "tak": "taket", "träd": "trädet", "arbete": "arbetet", "problem": "problemet",
    "exempel": "exemplet", "system": "systemet", "program": "programmet",
    "företag": "företaget", "universitet": "universitetet",
    "bibliotek": "biblioteket", "sjukhus": "sjukhuset", "område": "området",
    "samhälle": "samhället", "beslut": "beslutet", "förslag": "förslaget",
    "möte": "mötet", "vatten": "vattnet", "liv": "livet", "ljus": "ljuset",
    "väder": "vädret", "tåg": "tåget", "huvud": "huvudet", "fall": "fallet",
    "sätt": "sättet", "ämne": "ämnet", "avtal": "avtalet", "pris": "priset",
    "värde": "värdet", "resultat": "resultatet", "mål": "målet",
    "projekt": "projektet", "ord": "ordet", "år": "året",
}

# Common adjectives: (uter / common-gender form, neuter -t form).
ADJECTIVES = {
    "stor": "stort", "liten": "litet", "ny": "nytt", "gammal": "gammalt",
    "fin": "fint", "röd": "rött", "blå": "blått", "grön": "grönt",
    "vit": "vitt", "gul": "gult", "lång": "långt", "hög": "högt",
    "låg": "lågt", "bred": "brett", "smal": "smalt", "tung": "tungt",
    "varm": "varmt", "kall": "kallt", "glad": "glatt", "vacker": "vackert",
    "ful": "fult", "snäll": "snällt", "typisk": "typiskt", "vanlig": "vanligt",
    "viktig": "viktigt", "enkel": "enkelt", "svår": "svårt", "öppen": "öppet",
    "svensk": "svenskt", "klar": "klart", "ren": "rent", "hel": "helt",
    "fri": "fritt", "säker": "säkert", "tydlig": "tydligt", "möjlig": "möjligt",
    "nödvändig": "nödvändigt", "offentlig": "offentligt",
    "privat": "privat", "social": "socialt", "ekonomisk": "ekonomiskt",
    "politisk": "politiskt", "nationell": "nationellt", "lokal": "lokalt",
}

FUNCTION_WORDS = {
    "och", "att", "som", "i", "på", "för", "är", "har", "en", "ett", "det",
    "den", "de", "med", "till", "av", "från", "om", "men", "eller", "så",
    "vid", "under", "över", "efter", "utan", "mellan", "hos", "än",
}

# Quotes are handled in detokenize with open/close state, not these sets.
CLOSING_PUNCT = set(".,!?;:)}]")
OPENING_PUNCT = set("([{")
TOKEN_RE = re.compile(r"\w+|[^\w\s]", re.UNICODE)
WIKI_NOISE = re.compile(
    r"https?://|www\.|\[\d+\]|\{\{|\[\[|\]\]|==|^\||^\*|<[a-z/]|file:|fil:",
    re.IGNORECASE,
)


def normalize_text(s: str) -> str:
    """Casefold, fold quotes/nbsp, strip punctuation, collapse whitespace.

    Used only by the leak filter (and to reject no-op corruptions). Punctuation
    is removed so a toy sentence and the same string without a trailing period
    still match.
    """
    s = s.replace("\u00a0", " ").replace("’", "'").replace("‘", "'")
    s = s.replace("”", '"').replace("“", '"')
    s = s.casefold()
    s = re.sub(r"[^\w\s]+", " ", s, flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text)


def detokenize(tokens: list[str]) -> str:
    """Join tokens; glue closing punctuation and closing quotes to the previous word.

    ASCII quotes toggle open/close; « opens and » closes. This keeps
    ``"Hej!"`` and ``«Hej»`` glued instead of ``"Hej! "och`` / ``«Hej »``.
    """
    parts: list[str] = []
    glue_next = False
    ascii_quote_open = False
    for tok in tokens:
        if not tok:
            continue
        close_quote = (tok in {'"', "'"} and ascii_quote_open) or tok == "»"
        open_quote = (tok in {'"', "'"} and not ascii_quote_open) or tok == "«"
        if not parts:
            parts.append(tok)
        elif tok in CLOSING_PUNCT or close_quote:
            parts.append(tok)
        elif glue_next:
            parts.append(tok)
        else:
            parts.append(" ")
            parts.append(tok)
        if tok in {'"', "'"}:
            ascii_quote_open = not ascii_quote_open
        glue_next = tok in OPENING_PUNCT or open_quote
    return "".join(parts)


def _check_detokenize() -> None:
    """Tiny inline checks for the quote-spacing cases flagged in review."""
    cases = [
        'Han sa: "Hej!" och gick.',
        "«Hej» sa han.",
        "Hon sa att det gick bra.",
    ]
    for text in cases:
        got = detokenize(tokenize(text))
        if got != text:
            raise AssertionError(f"detokenize check failed: {text!r} -> {got!r}")


def tokens_sane(tokens: list[str]) -> bool:
    if not tokens:
        return False
    for tok in tokens:
        if tok == "" or tok.isspace() or " " in tok or "\n" in tok:
            return False
    return True


def apply_case(old: str, new: str) -> str:
    if old.isupper():
        return new.upper()
    if old[:1].isupper():
        return new[:1].upper() + new[1:]
    return new


def word_indexes(tokens: list[str]) -> list[int]:
    return [i for i, t in enumerate(tokens) if re.search(r"[^\W\d]", t, re.UNICODE)]


def commit(original: str, tokens: list[str]) -> str | None:
    if not tokens_sane(tokens):
        return None
    out = detokenize(tokens)
    if not out or normalize_text(out) == normalize_text(original):
        return None
    # Reject leftover empty or obviously broken fragments (e.g. mid-word splits).
    if re.search(r"\s{2,}|^\s|\s$", out):
        return None
    return out


def corrupt_en_ett(text: str, rng: random.Random) -> tuple[str, str] | None:
    """Swap en/ett only when the following word is on the matching gender list."""
    tokens = tokenize(text)
    options = []
    idx = word_indexes(tokens)
    for j, i in enumerate(idx[:-1]):
        art = tokens[i].lower()
        nxt_i = idx[j + 1]
        noun = tokens[nxt_i].lower()
        if art == "en" and noun in EN_NOUNS:
            options.append((i, "ett", "en/ett swap before known en-noun"))
        elif art == "ett" and noun in ETT_NOUNS:
            options.append((i, "en", "en/ett swap before known ett-noun"))
    if not options:
        return None
    i, new, desc = rng.choice(options)
    tokens = list(tokens)
    tokens[i] = apply_case(tokens[i], new)
    out = commit(text, tokens)
    return (out, desc) if out else None


def corrupt_adjective_agreement(text: str, rng: random.Random) -> tuple[str, str] | None:
    """Mismatch adjective -t only for known adjectives after en/ett."""
    tokens = tokenize(text)
    uter_to_neut = ADJECTIVES
    neut_to_uter = {v: k for k, v in ADJECTIVES.items() if k != v}
    options = []
    idx = word_indexes(tokens)
    for j, i in enumerate(idx[:-1]):
        art = tokens[i].lower()
        adj_i = idx[j + 1]
        adj = tokens[adj_i].lower()
        if art == "en" and adj in uter_to_neut:
            options.append((adj_i, uter_to_neut[adj], "adjective neuter -t after en"))
        elif art == "ett" and adj in neut_to_uter:
            options.append((adj_i, neut_to_uter[adj], "adjective uter form after ett"))
    if not options:
        return None
    i, new, desc = rng.choice(options)
    tokens = list(tokens)
    tokens[i] = apply_case(tokens[i], new)
    out = commit(text, tokens)
    return (out, desc) if out else None


def corrupt_definite(text: str, rng: random.Random) -> tuple[str, str] | None:
    """Missing or doubled definite form, only via an explicit indefinite/definite list."""
    indefinite_of = {v: k for k, v in DEFINITE_PAIRS.items()}
    tokens = tokenize(text)
    idx = word_indexes(tokens)
    options = []
    for j, i in enumerate(idx):
        w = tokens[i].lower()
        if w in DEFINITE_PAIRS:
            # Double definite: "ett hus" / "en bok" -> "ett huset" / "en boken"
            if j > 0 and tokens[idx[j - 1]].lower() in {"en", "ett"}:
                options.append((i, DEFINITE_PAIRS[w], "indefinite article + definite noun"))
        elif w in indefinite_of:
            options.append((i, indefinite_of[w], "stripped definite form"))
            # Doubling with an extra article in front of an already definite noun
            options.append((i, None, "indefinite article before definite noun"))
    if not options:
        return None
    i, new, desc = rng.choice(options)
    tokens = list(tokens)
    if new is None:
        article = "ett" if tokens[i].lower() in {
            DEFINITE_PAIRS[n] for n in ETT_NOUNS if n in DEFINITE_PAIRS
        } else "en"
        if tokens[i][:1].isupper():
            article = article[:1].upper() + article[1:]
        tokens.insert(i, article)
        desc = "indefinite article before definite noun"
    else:
        tokens[i] = apply_case(tokens[i], new)
    out = commit(text, tokens)
    return (out, desc) if out else None


def corrupt_delete_function_word(text: str, rng: random.Random) -> tuple[str, str] | None:
    tokens = tokenize(text)
    idx = word_indexes(tokens)
    if len(idx) < 5:
        return None
    mid = idx[1:-1]
    hits = [i for i in mid if tokens[i].lower() in FUNCTION_WORDS]
    if not hits:
        return None
    i = rng.choice(hits)
    desc = f"deleted function word '{tokens[i]}'"
    tokens = list(tokens)
    tokens.pop(i)
    out = commit(text, tokens)
    return (out, desc) if out else None


def corrupt_adjacent_swap(text: str, rng: random.Random) -> tuple[str, str] | None:
    """Swap two adjacent content words, skipping edges, function words, and identical tokens."""
    tokens = tokenize(text)
    idx = word_indexes(tokens)
    if len(idx) < 5:
        return None
    cands = []
    # Avoid first and last word (capitalization / final punctuation edge cases).
    for a, b in zip(idx[1:-2], idx[2:-1]):
        if b != a + 1:
            continue
        wa, wb = tokens[a], tokens[b]
        if not (wa.isalpha() and wb.isalpha()):
            continue
        if len(wa) < 3 or len(wb) < 3:
            continue
        if wa.lower() == wb.lower():
            continue
        if wa.lower() in FUNCTION_WORDS or wb.lower() in FUNCTION_WORDS:
            continue
        cands.append((a, b))
    if not cands:
        return None
    a, b = rng.choice(cands)
    tokens = list(tokens)
    tokens[a], tokens[b] = tokens[b], tokens[a]
    # Keep sentence-initial capitalization on the first token only; we did not swap it.
    out = commit(text, tokens)
    return (out, "adjacent content-word swap") if out else None


# --- Extra closed-list rules used by the graded (run 2) synthetic data ------

# Modal / auxiliary verbs that must be followed by an infinitive.
MODALS = {"kan", "kunde", "ska", "skulle", "vill", "ville", "måste", "får", "fick", "brukar", "bör", "borde"}

# Infinitive -> present tense. "kan gå" -> "kan går" is always ungrammatical.
INFINITIVE_TO_PRESENT = {
    "gå": "går", "äta": "äter", "läsa": "läser", "skriva": "skriver",
    "komma": "kommer", "göra": "gör", "se": "ser", "ta": "tar", "ha": "har",
    "bli": "blir", "vara": "är", "ge": "ger", "köpa": "köper", "resa": "reser",
    "bo": "bor", "arbeta": "arbetar", "prata": "pratar", "tala": "talar",
    "hjälpa": "hjälper", "träffa": "träffar", "spela": "spelar", "sova": "sover",
    "dricka": "dricker", "åka": "åker", "köra": "kör", "betala": "betalar",
    "lösa": "löser", "förstå": "förstår", "säga": "säger", "tänka": "tänker",
    "leva": "lever", "använda": "använder", "behöva": "behöver", "välja": "väljer",
    "hitta": "hittar", "öppna": "öppnar", "stanna": "stannar", "börja": "börjar",
    "sluta": "slutar", "flytta": "flyttar", "studera": "studerar", "lära": "lär",
    "känna": "känner", "visa": "visar", "skapa": "skapar", "påverka": "påverkar",
}

# Fronted adverbials that force verb-second order ("Idag går jag", not "Idag jag går").
V2_ADVERBS = {"idag", "igår", "imorgon", "sedan", "sen", "därför", "nu", "då", "ofta",
              "ibland", "alltid", "tyvärr", "snart", "plötsligt", "här", "där", "dessutom"}
V2_TWO_WORD = {("i", "dag"), ("i", "går"), ("i", "morgon"), ("i", "kväll"), ("i", "år")}
FINITE_VERBS = {
    "är", "var", "har", "hade", "kan", "kunde", "ska", "skulle", "vill", "ville",
    "måste", "går", "gick", "kommer", "kom", "blir", "blev", "finns", "fanns",
    "får", "fick", "gör", "gjorde", "tar", "tog", "ser", "såg", "åker", "åkte",
    "bor", "bodde", "arbetar", "arbetade", "brukar", "börjar", "började", "känner",
}
SUBJECT_PRONOUNS = {"jag", "du", "han", "hon", "vi", "ni", "de", "den", "det", "man"}
# Subordinate clauses put "inte" (and aldrig, alltid) before the finite verb:
# "eftersom jag inte har tid". Moving the verb in front ("eftersom jag har inte
# tid") is a common learner error. Left out on purpose: för and så (coordinating,
# so main-clause order is correct) and a bare att (main-clause order in
# att-clauses is widely accepted, "han sa att han kunde inte komma").
SUBORDINATORS = {"eftersom", "om", "när", "medan", "innan", "fast", "ifall"}
SUBORDINATOR_PAIRS = {("trots", "att"), ("därför", "att")}
CLAUSE_ADVERBS = {"inte", "aldrig", "alltid"}


OPS = [
    ("en_ett", corrupt_en_ett),
    ("adjective_agreement", corrupt_adjective_agreement),
    ("definite", corrupt_definite),
    ("deletion", corrupt_delete_function_word),
    ("adjacent_swap", corrupt_adjacent_swap),
]

# Two extra closed-list rules for the graded data (added in v6 to get more
# 2- and 3-error versions; see NOTES_dropped_rules.md):

# Weak adjective form after a definite determiner or possessive must stay weak:
# "den stora bilen" -> "den stor bilen" is always wrong.
WEAK_DETERMINERS = {
    "den", "det", "de", "denna", "detta", "dessa", "min", "mitt", "mina", "din", "ditt",
    "dina", "sin", "sitt", "sina", "hans", "hennes", "vår", "vårt", "våra", "deras",
}
WEAK_IRREGULAR = {"gammal": "gamla", "liten": "lilla", "vacker": "vackra", "enkel": "enkla",
                  "öppen": "öppna", "säker": "säkra"}
WEAK_TO_STRONG = {
    WEAK_IRREGULAR.get(uter, uter + "a"): uter
    for uter in ADJECTIVES
    if not uter.endswith(("a", "å"))  # skip blå (weak = strong)
}

# Object pronoun after a preposition -> subject form: "med mig" -> "med jag".
# Prepositions that can also be conjunctions (för, om, efter) are left out, and
# dem -> de is left out because "till de flesta" is fine, and honom -> han
# because object "han" is accepted in informal Swedish.
CASE_PREPOSITIONS = {"till", "med", "av", "på", "hos", "åt", "från", "utan", "mot", "bredvid", "framför", "bakom"}
OBJECT_TO_SUBJECT = {"mig": "jag", "dig": "du", "henne": "hon", "oss": "vi"}


# --- Edit sites for the graded (run 2) synthetic data ------------------------
#
# Each rule lists every place in a sentence where it can make one error. A site
# records the token positions it reads or changes ("touched"), so a 2- or
# 3-error version can combine sites whose touched positions are disjoint: the
# edits sit at different, non-overlapping places and no span is edited twice.
# The same rule may fire at two different places (e.g. two en/ett articles).


@dataclass(frozen=True)
class Site:
    rule: str
    touched: frozenset  # token indices read or changed by this edit
    kind: str  # "replace", "insert_before" or "swap"
    index: int
    value: str = ""


def edit_sites(tokens: list[str], subclause_negation: bool = False) -> list[Site]:
    """All single-error sites in a tokenized sentence (closed word lists only).

    subclause_negation adds the run 3 rule; it is off by default so runs 1 and 2
    rebuild byte for byte.
    """
    sites: list[Site] = []
    idx = word_indexes(tokens)
    low = [t.lower() for t in tokens]
    indefinite_of = {v: k for k, v in DEFINITE_PAIRS.items()}
    neut_to_uter = {v: k for k, v in ADJECTIVES.items() if k != v}
    ett_definites = {DEFINITE_PAIRS[n] for n in ETT_NOUNS if n in DEFINITE_PAIRS}
    for j, i in enumerate(idx):
        w = low[i]
        prev = idx[j - 1] if j > 0 else None
        nxt = idx[j + 1] if j + 1 < len(idx) else None
        if nxt is not None:
            nw = low[nxt]
            # en/ett swap before a noun on the matching gender list: "en bok" -> "ett bok"
            if (w == "en" and nw in EN_NOUNS) or (w == "ett" and nw in ETT_NOUNS):
                sites.append(Site("en_ett", frozenset({i, nxt}), "replace", i, "ett" if w == "en" else "en"))
            # adjective agreement after en/ett: "en stor" -> "en stort", "ett stort" -> "ett stor"
            if w == "en" and nw in ADJECTIVES and ADJECTIVES[nw] != nw:
                sites.append(Site("adjective_agreement", frozenset({i, nxt}), "replace", nxt, ADJECTIVES[nw]))
            elif w == "ett" and nw in neut_to_uter:
                sites.append(Site("adjective_agreement", frozenset({i, nxt}), "replace", nxt, neut_to_uter[nw]))
            # present tense after a modal: "kan gå" -> "kan går"
            if w in MODALS and nxt == i + 1 and nw in INFINITIVE_TO_PRESENT:
                sites.append(Site("verb_form", frozenset({i, nxt}), "replace", nxt, INFINITIVE_TO_PRESENT[nw]))
            # weak adjective -> strong form after den/det/possessive: "den stora" -> "den stor"
            if w in WEAK_DETERMINERS and nw in WEAK_TO_STRONG:
                sites.append(Site("weak_adjective", frozenset({i, nxt}), "replace", nxt, WEAK_TO_STRONG[nw]))
            # object pronoun after a preposition -> subject form: "med mig" -> "med jag"
            if w in CASE_PREPOSITIONS and nxt == i + 1 and nw in OBJECT_TO_SUBJECT:
                sites.append(Site("pronoun_case", frozenset({i, nxt}), "replace", nxt, OBJECT_TO_SUBJECT[nw]))
        # definite form, explicit noun pairs only
        if w in DEFINITE_PAIRS and prev is not None and low[prev] in {"en", "ett"}:
            # "en bok" -> "en boken"
            sites.append(Site("definite", frozenset({prev, i}), "replace", i, DEFINITE_PAIRS[w]))
        elif w in indefinite_of:
            # "den boken" / "den gamla boken" -> "den bok" / "den gamla bok". Stripping is
            # only done after a definite determiner, because elsewhere the bare form is
            # often fine ("på landet" -> "på land", "vattnet" -> "vatten").
            det = prev
            if det is not None and low[det] in WEAK_TO_STRONG and j > 1:
                det = idx[j - 2]
            if det is not None and low[det] in {"den", "det", "denna", "detta"}:
                touched = frozenset(range(det, i + 1))
                sites.append(Site("definite", touched, "replace", i, indefinite_of[w]))
            # "boken" -> "en boken" (article before a definite noun)
            article = "ett" if w in ett_definites else "en"
            sites.append(Site("definite", frozenset({i}), "insert_before", i, article))
    # V2 after a fronted adverbial + finite verb + subject pronoun: "Idag går jag" -> "Idag jag går"
    if len(tokens) >= 4:
        v = 1 if low[0] in V2_ADVERBS else 2 if (low[0], low[1]) in V2_TWO_WORD else 0
        if v and v + 1 < len(tokens) and low[v] in FINITE_VERBS and low[v + 1] in SUBJECT_PRONOUNS:
            sites.append(Site("v2_word_order", frozenset(range(v + 2)), "swap", v))
    # Negation in a subordinate clause: "eftersom jag inte har" -> "eftersom jag har inte"
    if subclause_negation:
        n = len(tokens)
        for i in range(n):
            # "som inte har" -> "som har inte" (som is the subject)
            if low[i] == "som" and i + 2 < n and low[i + 1] in CLAUSE_ADVERBS and low[i + 2] in FINITE_VERBS:
                sites.append(Site("subclause_negation", frozenset(range(i, i + 3)), "swap", i + 1))
            # "eftersom jag inte har" / "trots att jag inte har" -> "... har inte"
            if low[i] in SUBORDINATORS:
                start = i
            elif i > 0 and (low[i - 1], low[i]) in SUBORDINATOR_PAIRS:
                start = i - 1
            else:
                continue
            if (i + 3 < n and low[i + 1] in SUBJECT_PRONOUNS and low[i + 2] in CLAUSE_ADVERBS
                    and low[i + 3] in FINITE_VERBS):
                sites.append(Site("subclause_negation", frozenset(range(start, i + 4)), "swap", i + 2))
    # Skip any site that touches part of a hyphenated word: "ett-ord" -> "en-ord"
    # edits a grammar term, not the grammar, and "1800-talet" is not a noun phrase.
    hyphenated = {k for k, t in enumerate(tokens) if t == "-"}
    near_hyphen = {k + d for k in hyphenated for d in (-1, 0, 1)}
    return [s for s in sites if not (s.touched & near_hyphen)]


def apply_sites(text: str, chosen: list[Site]) -> str | None:
    """Apply non-overlapping sites to one sentence; None if the result is not usable.

    The sentence is rebuilt from the original character offsets, so all
    whitespace and punctuation outside the edited tokens stays byte-identical
    (no detokenizer artefacts such as "1800 - talet").
    """
    matches = list(TOKEN_RE.finditer(text))
    out = [m.group() for m in matches]
    inserts: dict[int, str] = {}
    for site in chosen:
        if site.kind == "replace":
            out[site.index] = apply_case(out[site.index], site.value)
        elif site.kind == "swap":
            a, b = site.index, site.index + 1
            out[a], out[b] = out[b], out[a]
        elif site.kind == "insert_before":
            article = site.value
            if site.index == 0:  # "Boken ..." -> "En boken ..."
                article = article.capitalize()
                out[0] = out[0][:1].lower() + out[0][1:]
            inserts[site.index] = article + " "
    pieces = [text[: matches[0].start()]]
    for i, m in enumerate(matches):
        gap_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        pieces += [inserts.get(i, ""), out[i], text[m.end() : gap_end]]
    result = "".join(pieces)
    return None if normalize_text(result) == normalize_text(text) else result


def _site_order(sites: list[Site], rng: random.Random, definite_weight: float) -> list[int]:
    """Order in which sites are tried when building one multi-edit version.

    Each site gets a key rng.random() ** (1 / weight) (Efraimidis–Spirakis);
    higher keys come first. Non-definite rules have weight 1; a definite site
    has weight ``definite_weight`` (default 0.25), so it is less likely to be
    tried early. A weight of 0 puts definite sites last, but they can still be
    used to fill a version if other sites are not enough. Ties break by index.
    """
    keyed = []
    for i, site in enumerate(sites):
        weight = definite_weight if site.rule == "definite" else 1.0
        key = -1.0 if weight <= 0 else rng.random() ** (1.0 / weight)
        keyed.append((i, key))
    keyed.sort(key=lambda item: (-item[1], item[0]))
    return [i for i, _ in keyed]


def disjoint_sets(
    sites: list[Site],
    k: int,
    rng: random.Random,
    n_wanted: int,
    tries: int = 50,
    definite_weight: float = 1.0,
    max_definite: int | None = None,
) -> list[list[Site]]:
    """Up to n_wanted different sets of k sites with pairwise disjoint touched positions.

    For 2- and 3-error versions, pass definite_weight < 1 and max_definite=1 so a
    version uses the definite rule at most once and samples it less often than
    the other rules. 1-error versions keep the default (uniform, no cap).
    """
    found: list[list[Site]] = []
    seen: set[frozenset] = set()
    n_tries = tries if k == 1 else max(tries, 80)
    for _ in range(n_tries):
        if len(found) >= n_wanted:
            break
        if k == 1 and definite_weight == 1.0 and max_definite is None:
            order = list(range(len(sites)))
            rng.shuffle(order)
        else:
            order = _site_order(sites, rng, definite_weight)
        chosen: list[int] = []
        used: set[int] = set()
        n_def = 0
        for i in order:
            if sites[i].touched & used:
                continue
            if max_definite is not None and sites[i].rule == "definite" and n_def >= max_definite:
                continue
            chosen.append(i)
            used |= sites[i].touched
            if sites[i].rule == "definite":
                n_def += 1
            if len(chosen) == k:
                break
        key = frozenset(chosen)
        if len(chosen) == k and key not in seen:
            seen.add(key)
            found.append([sites[i] for i in sorted(chosen)])
    return found


def sentence_variants(
    text: str,
    rng: random.Random,
    max_errors: int,
    variants_per_n: dict[int, int],
    definite_weight: float = 1.0,
    subclause_negation: bool = False,
):
    """Corrupted versions of one sentence: [(text, n_errors, [rule, ...]), ...].

    For each error count n (1..max_errors) up to variants_per_n[n] versions are
    made, each from a different set of n non-overlapping sites. 1-error versions
    sample sites uniformly. 2- and 3-error versions use each 'definite' site at
    most once, and sample definite sites with relative weight definite_weight.
    """
    tokens = tokenize(text)
    sites = edit_sites(tokens, subclause_negation)
    versions, seen = [], {normalize_text(text)}

    def add_versions(n: int, picker: random.Random, **kwargs) -> None:
        for chosen in disjoint_sets(sites, n, picker, variants_per_n.get(n, 0), **kwargs):
            out = apply_sites(text, chosen)
            if out is None or normalize_text(out) in seen:
                continue
            seen.add(normalize_text(out))
            versions.append((out, n, [s.rule for s in chosen]))

    # 1-error versions first, uniform, on the caller's rng, so they do not
    # change when --definite_weight or the multi-edit try count changes.
    add_versions(1, rng)
    child = random.Random(rng.getrandbits(64))
    for n in range(2, max_errors + 1):
        add_versions(n, child, definite_weight=definite_weight, max_definite=1)
    return versions


def apply_corruptions(
    text: str, rng: random.Random, n_errors: int, ops=None
) -> tuple[str, list[str]] | None:
    remaining = list(ops if ops is not None else OPS)
    rng.shuffle(remaining)
    applied = []
    current = text
    for _ in range(n_errors):
        made = False
        for i, (name, fn) in enumerate(remaining):
            result = fn(current, rng)
            if result is not None:
                current, desc = result
                applied.append(f"{name}: {desc}")
                remaining.pop(i)
                made = True
                break
        if not made:
            break
    if not applied:
        return None
    return current, applied


def score_for_errors(n: int, rng: random.Random) -> float:
    if n <= 0:
        return rng.choice([0.95, 0.95, 0.95, 0.95, 1.0, 0.9])
    if n == 1:
        return rng.choice([0.40, 0.40, 0.40, 0.45, 0.35])
    if n == 2:
        return rng.choice([0.25, 0.25, 0.20, 0.30])
    return rng.choice([0.15, 0.15, 0.10, 0.20])


def label_of(score: float) -> str:
    return "good" if score >= 0.7 else "poor"


def split_sentences(article: str) -> list[str]:
    parts = []
    for block in re.split(r"\n+", article):
        block = block.strip()
        if not block or block.startswith("="):
            continue
        parts.extend(re.split(r"(?<=[.!?])\s+(?=[A-ZÅÄÖ])", block))
    return parts


def is_clean_sentence(s: str, min_words: int, max_words: int) -> bool:
    s = s.strip()
    if not re.match(r"^[A-ZÅÄÖ0-9\"«]", s):
        return False
    if not re.search(r"[.!?]$", s):
        return False
    if WIKI_NOISE.search(s) or "@" in s or re.search(r"\d{5,}", s):
        return False
    words = s.split()
    if not (min_words <= len(words) <= max_words):
        return False
    letters = sum(ch.isalpha() for ch in s)
    if letters / max(len(s), 1) < 0.7:
        return False
    if s.count("(") != s.count(")"):
        return False
    return True


def load_wiki_sentences(args, rng: random.Random) -> list[str]:
    from datasets import load_dataset

    last_err: Exception | None = None
    dataset = None
    for kwargs in (
        {"path": args.wiki_dataset, "name": args.wiki_config, "split": "train", "streaming": True},
        {
            "path": args.wiki_dataset,
            "name": args.wiki_config,
            "split": "train",
            "streaming": True,
            "trust_remote_code": True,
        },
    ):
        try:
            dataset = load_dataset(**kwargs)
            break
        except TypeError:
            last_err = None
        except Exception as exc:
            last_err = exc
    if dataset is None:
        raise SystemExit(
            f"Could not load {args.wiki_dataset} ({args.wiki_config}). Last error: {last_err}."
        )

    seen: set[str] = set()
    pool: list[str] = []
    articles = 0
    for row in dataset:
        articles += 1
        text = row.get("text") or row.get("content") or ""
        if not text:
            continue
        for sent in split_sentences(text):
            sent = " ".join(sent.split())
            if sent in seen or not is_clean_sentence(sent, args.min_words, args.max_words):
                continue
            seen.add(sent)
            pool.append(sent)
            if len(pool) >= args.wiki_pool_size:
                break
        if len(pool) >= args.wiki_pool_size or articles >= args.max_wiki_articles:
            break
    if len(pool) < args.min_wiki_sentences:
        raise SystemExit(
            f"Only collected {len(pool)} Wikipedia sentences "
            f"(need at least {args.min_wiki_sentences})."
        )
    rng.shuffle(pool)
    return pool


def pick_field(row, *names: str):
    lower = {str(k).lower(): k for k in row.keys()}
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
        key = lower.get(name.lower())
        if key is not None and row[key] not in (None, ""):
            return row[key]
    raise KeyError(f"None of {names} found in row keys {list(row.keys())}")


def dalaj2_is_correct(label) -> bool:
    """HF ClassLabel: 0 = correct, 1 = incorrect (verified from the dataset card)."""
    if isinstance(label, str):
        low = label.lower()
        if low in {"correct", "good"}:
            return True
        if low in {"incorrect", "poor", "wrong"}:
            return False
    return int(label) == 0


def load_dalaj_v2_train(max_rows: int = 0) -> list[dict]:
    """DaLAJ-GED-Superlim 2.0 train split only.

    Location: Hugging Face `sprakbanken-se/superlim-2` (canonical; `sbx/superlim-2`
    is a fallback alias), config `dalaj-ged-superlim`. Fields from the dataset
    card / features: `sentence`, `label` (ClassLabel 0=correct, 1=incorrect),
    `meta` (struct). Official page: https://sprakbanken.se/en/resources/dalaj-ged-superlim
    License: CC BY 4.0. Splits: train 35,581 / dev 4,702 / test 4,371.
    """
    from datasets import load_dataset

    last_err: Exception | None = None
    split = None
    split_name = "train" if max_rows <= 0 else f"train[:{max_rows}]"
    loaded_from = None
    for repo in ("sprakbanken-se/superlim-2", "sbx/superlim-2"):
        try:
            split = load_dataset(repo, "dalaj-ged-superlim", split=split_name)
            loaded_from = repo
            break
        except Exception as exc:
            last_err = exc
            print(f"  {repo} ({split_name}) failed: {exc}", flush=True)
    if split is None:
        raise SystemExit(
            "Could not load DaLAJ-GED-Superlim 2.0 "
            "(tried sprakbanken-se/superlim-2 then sbx/superlim-2, "
            "config dalaj-ged-superlim, split train). "
            f"Last error: {last_err}."
        )
    print(f"  loaded DaLAJ 2.0 from {loaded_from} split {split_name}", flush=True)
    rows = []
    for i, row in enumerate(split):
        if max_rows > 0 and i >= max_rows:
            break
        sentence = pick_field(row, "sentence", "text")
        label = pick_field(row, "label")
        meta = row.get("meta") or {}
        error = ""
        if isinstance(meta, dict):
            error = meta.get("error_label") or ""
        rows.append(
            {
                "text": sentence.strip(),
                "correct": dalaj2_is_correct(label),
                "error": error or ("dalaj2_incorrect" if not dalaj2_is_correct(label) else ""),
                "id_suffix": i,
                # Raw sentence + meta, only used by the graded paste-back (run 2).
                "raw": sentence,
                "meta": meta if isinstance(meta, dict) else {},
            }
        )
    if not rows:
        raise SystemExit("DaLAJ 2.0 train loaded but contained no rows.")
    return rows


def load_dalaj_v1_train() -> list[dict]:
    """Fallback only: DaLAJ 1.0 train from AI-Sweden/SuperLim (CC BY 4.0)."""
    from datasets import load_dataset

    last_err: Exception | None = None
    ds = None
    for fn in (
        lambda: load_dataset("AI-Sweden/SuperLim", "dalaj"),
        lambda: load_dataset("AI-Sweden/SuperLim", "DaLAJ"),
        lambda: load_dataset("AI-Sweden/SuperLim", data_files={"train": "data/DaLAJ/train.csv"}),
    ):
        try:
            ds = fn()
            break
        except Exception as exc:
            last_err = exc
    if ds is None:
        raise SystemExit(f"Could not load DaLAJ 1.0. Last error: {last_err}.")
    split = ds["train"] if hasattr(ds, "keys") and "train" in ds else ds
    rows = []
    for i, row in enumerate(split):
        original = pick_field(row, "original_sentence", "original", "incorrect").strip()
        corrected = pick_field(row, "corrected_sentence", "corrected", "correct").strip()
        rows.append({"text": corrected, "correct": True, "error": "", "id_suffix": f"{i}-good"})
        rows.append({"text": original, "correct": False, "error": "dalaj1_original", "id_suffix": f"{i}-poor"})
    return rows


def scala_is_correct(label) -> bool:
    """ScaLA uses string labels correct/incorrect; if 0/1, 1 = correct (verified)."""
    if isinstance(label, str):
        low = label.lower()
        if low in {"correct", "good"}:
            return True
        if low in {"incorrect", "poor", "wrong"}:
            return False
        if low in {"1", "0"}:
            return low == "1"
    return int(label) == 1


def load_scala_full_train(max_rows: int = 0) -> list[dict]:
    from datasets import load_dataset

    last_err: Exception | None = None
    split = None
    split_name = "full_train" if max_rows <= 0 else f"full_train[:{max_rows}]"
    try:
        split = load_dataset("mteb/scala_sv_classification", split=split_name)
    except Exception as exc:
        last_err = exc
        try:
            loaded = load_dataset("mteb/scala_sv_classification")
            split = loaded["full_train"]
            if max_rows > 0:
                split = split.select(range(min(max_rows, len(split))))
        except Exception as exc2:
            last_err = exc2
    if split is None:
        raise SystemExit(
            "Could not load mteb/scala_sv_classification split full_train. "
            f"Last error: {last_err}."
        )
    rows = []
    for i, row in enumerate(split):
        if max_rows > 0 and i >= max_rows:
            break
        text = pick_field(row, "text", "sentence").strip()
        label = pick_field(row, "label", "labels")
        good = scala_is_correct(label)
        rows.append(
            {
                "text": text,
                "correct": good,
                "error": "" if good else "scala_incorrect",
                "id_suffix": i,
            }
        )
    if not rows:
        raise SystemExit("ScaLA-sv full_train loaded but contained no rows.")
    return rows


def make_record(id_, text, score, source, error, group) -> dict:
    return {
        "id": id_,
        "text": text,
        "score": float(score),
        "label": label_of(score),
        "source": source,
        "error": error,
        "group": group,
    }


def load_toy_jsonl(path: Path, kind: str) -> list[dict]:
    if not path.exists():
        raise SystemExit(f"{kind} not found at {path}")
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_toy_train_as_val(path: Path) -> list[dict]:
    if path.name != "train.jsonl":
        raise SystemExit(
            f"--toy_train must be named train.jsonl, got {path.name}. "
            "Do not pass the official test set as validation."
        )
    raw = load_toy_jsonl(path, "Toy train")
    return [
        make_record(
            f"toy-{r['id']}",
            r["text"],
            float(r["score"]),
            "toy_train_val_only",
            r.get("error") or "",
            f"toy-{r.get('group', r['id'])}",
        )
        for r in raw
    ]


def leak_texts(paths: list[Path]) -> set[str]:
    """Normalized texts that must not appear in the training split."""
    blocked: set[str] = set()
    for path in paths:
        if not path.exists():
            raise SystemExit(f"Needed for the leak filter but missing: {path}")
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if "text" not in row:
                    continue
                blocked.add(normalize_text(row["text"]))
    return blocked


def drop_leaks(records: list[dict], blocked: set[str]) -> tuple[list[dict], int]:
    kept = []
    n_drop = 0
    for rec in records:
        if normalize_text(rec["text"]) in blocked:
            n_drop += 1
            continue
        kept.append(rec)
    return kept, n_drop


def subsample_groups(records: list[dict], target: int, rng: random.Random) -> list[dict]:
    if len(records) <= target:
        return records
    by_group: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        by_group[str(rec["group"])].append(rec)
    groups = list(by_group.keys())
    rng.shuffle(groups)
    chosen: list[dict] = []
    for g in groups:
        batch = by_group[g]
        if len(chosen) + len(batch) > target and chosen and len(chosen) >= int(target * 0.95):
            break
        chosen.extend(batch)
        if len(chosen) >= target:
            break
    return chosen


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_dataset_card(path: Path, args, train: list[dict], val: list[dict], n_dropped: int) -> None:
    src_counts = Counter(r["source"] for r in train)
    lab_counts = Counter(r["label"] for r in train)
    lines = [
        "# Swedish Grammaticality Scores (training set)",
        "",
        "Generated by `build_data.py`. This is **not** the organizers' hidden test set.",
        "",
        "## License",
        "",
        "The combined dataset is released under **CC BY-SA 4.0** (share-alike),",
        "pending confirmation of the ScaLA-sv licence (the MTEB data card lists",
        "no licence; it is treated as CC BY-SA because it is UD-derived)"
        + (" and because Wikipedia text is CC BY-SA." if any(str(s).startswith(("wikipedia", "synthetic")) for s in src_counts) else "."),
        "Keep **DaLAJ-GED-Superlim 2.0** (and DaLAJ 1.0 if used) **CC BY 4.0** attribution:",
        "Volodina et al.; Språkbanken Text, University of Gothenburg.",
        "",
        "## Splits",
        "",
        f"- `train.jsonl`: {len(train)} examples used for training.",
        f"- `val.jsonl`: {len(val)} examples — official **toy train** only.",
        "- The official 120-row toy **test** was not used as training data.",
        f"  {n_dropped} candidate train rows were dropped because their normalized",
        "  text matched a toy-test or toy-train sentence (text match, not id).",
        "",
        "## Fields",
        "",
        "`id`, `text`, `score` (0–1), `label` (`good` if score ≥ 0.7 else `poor`),",
        "`source`, `error`, `group`.",
        "",
        "## Sources",
        "",
        "- **DaLAJ-GED-Superlim 2.0** train split from `sprakbanken-se/superlim-2`,",
        "  config `dalaj-ged-superlim` (fallback alias `sbx/superlim-2`).",
        "  Fields: `sentence`, `label` (0=correct, 1=incorrect), `meta`.",
        "  35,581 train / 4,702 dev / 4,371 test (dev/test unused).",
        "  License: CC BY 4.0. https://sprakbanken.se/en/resources/dalaj-ged-superlim",
        "- **ScaLA-sv** `full_train` from `mteb/scala_sv_classification`.",
        "  Fields: `text`, `label` (`correct` / `incorrect`). The MTEB data card",
        "  lists no licence; treated as CC BY-SA 4.0 pending confirmation.",
        "- **Official toy train** appears only in `val.jsonl`.",
    ]
    if any(s in src_counts for s in ("wikipedia_clean", "synthetic_corruption")):
        lines += [
            f"- **Synthetic / Wikipedia** from `{args.wiki_dataset}` config `{args.wiki_config}`",
            "  (CC BY-SA). Only conservative list-based corruptions were used;",
            "  see NOTES_dropped_rules.md.",
        ]
    if args.no_synthetic:
        lines.append("- Built with `--no_synthetic` (real datasets only).")
    else:
        lines.append(
            "- Default `--target_size` is 40000, which is below the real-data pool "
            "(DaLAJ 2.0 train 35,581 + ScaLA 7,446 ≈ 43k), so Wikipedia / synthetic "
            "rows are only added if you raise `--target_size` or a real source fails."
        )
    lines += [
        "",
        "## Train source counts",
        "",
    ]
    for k, v in sorted(src_counts.items()):
        lines.append(f"- {k}: {v}")
    lines += [
        "",
        f"Labels in train: {dict(lab_counts)}",
        "",
        "## Score mapping (heuristic, not human-rated)",
        "",
        "- Clean / correct: typically 0.95 (sometimes 0.90 or 1.0).",
        "- One synthetic error, DaLAJ incorrect, ScaLA incorrect: typically 0.40.",
        "- Two synthetic errors: typically 0.25; three: typically 0.15.",
        "",
        f"seed: {args.seed}; target_size: {args.target_size}",
        "",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --- Graded targets (run 2) --------------------------------------------------
#
# One label scale everywhere, taken from the toy-train medians:
# correct 0.95, 1 error 0.40, 2 errors 0.20, 3 errors 0.10.
# Never mixed with the two-level "binary" scheme used by run 1.

GRADED_TARGETS = {0: 0.95, 1: 0.40, 2: 0.20, 3: 0.10}


def norm_ws(text: str) -> str:
    """Whitespace normalisation used for DaLAJ paste-back matching: collapse runs, strip."""
    return re.sub(r"\s+", " ", text).strip()


def is_coctaill(row: dict) -> bool:
    return "COCTAILL" in str((row.get("meta") or {}).get("data_source") or "")


def group_key(correct_text: str) -> str:
    """Group id = hash of the correct sentence, so all its versions share one split."""
    return "g-" + hashlib.sha1(norm_ws(correct_text).encode("utf-8")).hexdigest()[:16]


def error_categories(error_label: str) -> list[str]:
    """DaLAJ error_label is a comma-separated list: M morphology, S word order (syntax),
    O orthography, L lexical, P punctuation; e.g. 'L, S'."""
    return [part.strip() for part in (error_label or "").split(",") if part.strip()]


def is_punctuation_error(error_label: str) -> bool:
    return "P" in error_categories(error_label)


def category_bucket(error_label: str) -> str:
    """'M', 'S', 'O' or 'L' for a pure single-label pair, else 'multi' / 'other'."""
    cats = error_categories(error_label)
    if len(cats) == 1 and cats[0] in {"M", "S", "O", "L"}:
        return cats[0]
    return "multi" if len(cats) > 1 else "other"


def paste_back_candidates(sentence: str, start: int, stop: int, correction: str) -> list[str]:
    """Replace sentence[start:stop] with the correction.

    Insertions (start == stop) carry no separating space in DaLAJ, so we also try
    adding a space after, before, or on both sides. Each candidate is whitespace
    normalised; the caller keeps the first one that exactly matches an existing
    DaLAJ correct sentence.
    """
    head, tail = sentence[:start], sentence[stop:]
    variants = [
        head + correction + tail,
        head + correction + " " + tail,
        head + " " + correction + tail,
        head + " " + correction + " " + tail,
    ]
    return [norm_ws(v) for v in variants]


def pair_dalaj(rows: list[dict], drop_pure_lexical: bool = False) -> tuple[list[dict], dict]:
    """Pair each DaLAJ incorrect sentence with its existing correct twin.

    Rule: paste meta.confusion_pair.correction into meta.error_span [start, stop);
    keep the pair only if the result (after norm_ws) exactly matches a DaLAJ
    correct sentence in the same split. This pairs existing sentences; it never
    creates new correct text. Punctuation errors (error_label contains 'P') are
    dropped. With drop_pure_lexical, matched pairs whose error_label is exactly
    'L' are dropped too (for when manual review finds lexical paste-backs read badly).
    """
    correct_texts = {norm_ws(r["text"]) for r in rows if r["correct"]}
    pairs: list[dict] = []
    counts = Counter()
    for r in rows:
        if r["correct"]:
            continue
        counts["incorrect_total"] += 1
        meta = r.get("meta") or {}
        label = meta.get("error_label") or ""
        if is_punctuation_error(label):
            counts["dropped_punctuation"] += 1
            continue
        span = meta.get("error_span") or {}
        pair = meta.get("confusion_pair") or {}
        start, stop, correction = span.get("start"), span.get("stop"), pair.get("correction")
        if start is None or stop is None or correction is None:
            counts["missing_span_or_correction"] += 1
            continue
        raw = r.get("raw", r["text"])
        match = next(
            (c for c in paste_back_candidates(raw, start, stop, correction) if c in correct_texts),
            None,
        )
        if match is None:
            counts["unmatched"] += 1
            continue
        counts["matched_pairs"] += 1
        bucket = category_bucket(label)
        counts[f"matched_{bucket}"] += 1
        if drop_pure_lexical and bucket == "L":
            counts["dropped_pure_lexical"] += 1
            continue
        pairs.append(
            {
                "incorrect": norm_ws(raw),
                "correct": match,
                "incorrect_span": pair.get("incorrect_span") or "",
                "correction": correction,
                "start": start,
                "stop": stop,
                "error_label": label,
                "category": bucket,
                "dalaj_row": r["id_suffix"],
            }
        )
    counts["kept_pairs"] = len(pairs)
    counts["distinct_correct_sentences"] = len({p["correct"] for p in pairs})
    return pairs, dict(sorted(counts.items()))


def pair_scala(rows: list[dict]) -> dict[str, str]:
    """Map ScaLA incorrect texts to their correct source sentence when it is in the split.

    ScaLA corruptions are one deleted word or two flipped neighbours, so we look
    for a correct sentence that becomes the incorrect one by one such edit.
    """
    by_variant: dict[str, str] = {}
    for r in rows:
        if not r["correct"]:
            continue
        toks = r["text"].split()
        for i in range(len(toks)):
            by_variant.setdefault(" ".join(toks[:i] + toks[i + 1 :]), r["text"])
            if i + 1 < len(toks):
                flipped = toks[:i] + [toks[i + 1], toks[i]] + toks[i + 2 :]
                by_variant.setdefault(" ".join(flipped), r["text"])
    return {
        r["text"]: by_variant[norm_ws(r["text"])]
        for r in rows
        if not r["correct"] and norm_ws(r["text"]) in by_variant
    }


def graded_record(id_, text, n_errors, source, error, group) -> dict:
    rec = make_record(id_, text, GRADED_TARGETS[min(n_errors, 3)], source, error, group)
    rec["n_errors"] = n_errors
    return rec


def build_graded(args, rng: random.Random, blocked: set[str]) -> tuple[list[dict], list[dict], list[dict], dict]:
    """Return (train, dev_pairs, dalaj_pairs, stats) for the graded scheme."""
    print("Loading DaLAJ-GED-Superlim 2.0 train (graded, same-sentence pairs)…", flush=True)
    dalaj = load_dalaj_v2_train(args.max_rows)
    pairs, pair_stats = pair_dalaj(dalaj, args.drop_pure_lexical)
    print(f"  DaLAJ paste-back: {json.dumps(pair_stats)}", flush=True)

    records: dict[tuple[str, str], dict] = {}  # (group, text) -> record; dedups shared correct twins

    def add(rec: dict) -> None:
        records.setdefault((rec["group"], rec["text"]), rec)

    for p in pairs:
        g = group_key(p["correct"])
        add(graded_record(f"dalaj2-{p['dalaj_row']}-c", p["correct"], 0, "dalaj2_pair_correct", "", g))
        add(graded_record(f"dalaj2-{p['dalaj_row']}", p["incorrect"], 1, "dalaj2_pair_incorrect", p["error_label"], g))

    syn_counts, rule_counts, variants_per_base = Counter(), Counter(), Counter()
    rule_counts_by_n: dict[int, Counter] = defaultdict(Counter)
    n_twice_definite = 0
    bases: list[str] = []
    if args.no_synthetic:
        print("Skipping synthetic same-sentence edits (--no_synthetic).", flush=True)
    else:
        # Base sentences: COCTAILL textbook sentences only. SweLL enters only
        # through the filtered paste-back pairs above. A clean sentence is added
        # only together with its own corruptions, so textbook style never
        # appears without same-style negatives.
        bases = sorted(
            {norm_ws(r["text"]) for r in dalaj if r["correct"] and is_coctaill(r)}
        )
        print(f"  {len(bases)} COCTAILL base sentences for synthetic edits", flush=True)
        # One 1-error version per base; up to --multi_edit_variants different
        # 2-error and 3-error versions, each from non-overlapping edit sites.
        per_n = {1: 1, 2: args.multi_edit_variants, 3: args.multi_edit_variants}
        for b_i, base in enumerate(bases):
            versions = sentence_variants(
                base, rng, args.max_errors, per_n, definite_weight=args.definite_weight,
                subclause_negation=args.subclause_negation,
            )
            if not versions:
                continue
            g = group_key(base)
            add(graded_record(f"syn-{b_i}-0", base, 0, "synthetic_base", "", g))
            variants_per_base[len(versions)] += 1
            for v_i, (text, n, rules) in enumerate(versions):
                syn_counts[n] += 1
                rule_counts.update(rules)
                rule_counts_by_n[n].update(rules)
                if n >= 2 and rules.count("definite") >= 2:
                    n_twice_definite += 1
                add(graded_record(f"syn-{b_i}-{n}-{v_i}", text, n, "synthetic_edit", "; ".join(rules), g))
        print(f"  synthetic edits by error count: {dict(sorted(syn_counts.items()))}", flush=True)
        print(f"  corrupted variants per base sentence: {dict(sorted(variants_per_base.items()))}", flush=True)

    print("Loading ScaLA-sv full_train…", flush=True)
    scala = load_scala_full_train(args.max_rows)
    twin_of = pair_scala(scala)
    for row in scala:
        if row["correct"]:
            g = group_key(row["text"])
        else:
            g = group_key(twin_of[row["text"]]) if row["text"] in twin_of else f"scala-{row['id_suffix']}"
        add(graded_record(f"scala-{row['id_suffix']}", row["text"], 0 if row["correct"] else 1, "scala_sv", row["error"], g))
    print(f"  ScaLA rows {len(scala)}, incorrect rows paired with their source sentence: {len(twin_of)}", flush=True)

    rows, n_dropped = drop_leaks(list(records.values()), blocked)
    print(f"Dropped {n_dropped} rows that leaked toy-test or toy-train text.", flush=True)

    # Held-out dev: whole groups that contain a correct version and >=1 corrupted twin.
    by_group: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_group[r["group"]].append(r)
    pair_groups = sorted(
        g for g, members in by_group.items()
        if any(m["n_errors"] == 0 for m in members) and any(m["n_errors"] > 0 for m in members)
    )
    # Stratify by the group's highest error count so the rare 2- and 3-error
    # groups also reach dev: dev_fraction of each stratum, but at least
    # --dev_min_groups groups (and never more than half of a stratum).
    strata: dict[int, list[str]] = defaultdict(list)
    for g in pair_groups:
        strata[max(m["n_errors"] for m in by_group[g])].append(g)
    dev_groups: set[str] = set()
    for _, groups in sorted(strata.items()):
        rng.shuffle(groups)
        n_dev = max(args.dev_min_groups, math.ceil(len(groups) * args.dev_fraction))
        dev_groups.update(groups[: min(n_dev, len(groups) // 2)])  # never more than half a stratum
    if args.dev_groups_from:
        # Reuse an earlier run's dev groups, so runs with different edit rules
        # are compared on the same held-out sentences (a new rule shifts the
        # rng stream and would otherwise reshuffle dev).
        with open(args.dev_groups_from, encoding="utf-8") as f:
            dev_groups = {json.loads(line)["group"] for line in f if line.strip()}
    dev = [r for r in rows if r["group"] in dev_groups]
    train = [r for r in rows if r["group"] not in dev_groups]
    assert not ({r["group"] for r in dev} & {r["group"] for r in train})

    if len(train) > args.target_size:
        train = subsample_groups(train, args.target_size, rng)

    stats = {
        "dalaj_paste_back": pair_stats,
        "synthetic_base_sentences_coctaill": len(bases),
        "synthetic_base_sentences_with_edits": sum(r["source"] == "synthetic_base" for r in rows),
        "drop_pure_lexical": args.drop_pure_lexical,
        "sources_train_plus_dev": dict(Counter(r["source"] for r in rows)),
        "dev_sources": dict(Counter(r["source"] for r in dev)),
        "multi_edit_variants": args.multi_edit_variants,
        "definite_weight": args.definite_weight,
        "subclause_negation": args.subclause_negation,
        "dev_groups_from": str(args.dev_groups_from) if args.dev_groups_from else None,
        "dev_min_groups": args.dev_min_groups,
        "synthetic_variants_per_base": {str(k): v for k, v in sorted(variants_per_base.items())},
        "synthetic_variants_per_base_max": max(variants_per_base, default=0),
        "synthetic_edits_by_rule": dict(sorted(rule_counts.items())),
        "synthetic_edits_by_rule_and_n_errors": {
            str(n): dict(sorted(c.items())) for n, c in sorted(rule_counts_by_n.items())
        },
        "synthetic_multi_edit_twice_definite": n_twice_definite,
        "synthetic_edits_by_n_errors": {str(k): v for k, v in sorted(syn_counts.items())},
        "scala_incorrect_paired": len(twin_of),
        "n_dropped_leaks": n_dropped,
        "n_dev_groups": len(dev_groups),
        "dev_n_errors": {str(k): v for k, v in sorted(Counter(r["n_errors"] for r in dev).items())},
        "train_n_errors": {str(k): v for k, v in sorted(Counter(r["n_errors"] for r in train).items())},
    }
    return train, dev, pairs, stats


def write_graded_card(path: Path, args, train: list[dict], dev: list[dict], val: list[dict], stats: dict) -> None:
    src_counts = Counter(r["source"] for r in train)
    lines = [
        "# Swedish Grammaticality Scores (training set, graded targets)",
        "",
        "Generated by `build_data.py --target_scheme graded`. Not the organizers' hidden test set.",
        "",
        "## License",
        "",
        "Released under **CC BY-SA 4.0**, pending confirmation of the ScaLA-sv licence",
        "(no licence on the MTEB card; treated as CC BY-SA because it is UD-derived).",
        "Keep **DaLAJ-GED-Superlim 2.0** CC BY 4.0 attribution: Volodina et al.;",
        "Språkbanken Text, University of Gothenburg.",
        "",
        "## Targets",
        "",
        "One scale for every source: correct 0.95, 1 error 0.40, 2 errors 0.20, 3 errors 0.10",
        "(medians of the official toy-train bins). Field `n_errors` holds the error count.",
        "",
        "## Splits",
        "",
        f"- `train.jsonl`: {len(train)} rows.",
        f"- `dev_pairs.jsonl`: {len(dev)} rows, held-out groups of same-sentence versions",
        "  (used only for pair win rate and error-count ordering).",
        f"- `val.jsonl`: {len(val)} rows, official **toy train** only.",
        "- `group` is a hash of the correct sentence; a group is never split across train and dev.",
        "  Dev groups are drawn per stratum of the group's highest error count (`--dev_fraction`,",
        "  at least `--dev_min_groups` groups, at most half of a stratum).",
        f"- {stats['n_dropped_leaks']} rows were dropped because their normalized text matched toy data.",
        "",
        "## Sources",
        "",
        "- **DaLAJ-GED-Superlim 2.0** train (`sprakbanken-se/superlim-2`, `dalaj-ged-superlim`).",
        "  Each incorrect sentence is paired with its correct twin: the correction from",
        "  `meta.confusion_pair.correction` is pasted into `meta.error_span` [start, stop)",
        "  (for insertions, start == stop, a separating space is also tried), and the pair is",
        "  kept only if the result exactly matches an existing DaLAJ correct sentence after",
        "  whitespace normalisation. Punctuation errors (`error_label` contains `P`) are dropped."
        + (" Pairs with `error_label` exactly `L` (lexical) are also dropped (`--drop_pure_lexical`)."
           if args.drop_pure_lexical else ""),
        "  These pairs are the only SweLL rows: incorrect 0.40, matched correct twin 0.95.",
        f"  Counts: {json.dumps(stats['dalaj_paste_back'])}",
        "- **Synthetic same-sentence edits** on DaLAJ **COCTAILL** (textbook) correct sentences only.",
        "  Rules on closed word lists: definite form (article + definite noun, stripped definite after",
        "  den/det/denna/detta), en/ett, adjective agreement after en/ett, weak adjective after a definite",
        "  determiner or possessive, present tense after a modal, object pronoun -> subject form after a",
        "  preposition, and V2 after a fronted adverbial. A 2- or 3-error version combines edit sites at",
        "  different, non-overlapping token positions (the same rule may fire at two places). Per sentence:",
        f"  one 1-error version and up to {args.multi_edit_variants} different 2-error and 3-error versions",
        f"  (`--multi_edit_variants`). A 2- or 3-error version uses the definite rule at most once,",
        f"  and samples it with relative weight {args.definite_weight} (`--definite_weight`; other rules = 1).",
        "  1-error versions are unchanged (uniform). Edited sentences keep the original spacing and punctuation.",
        f"  Corrupted versions per base sentence: {json.dumps(stats['synthetic_variants_per_base'])}",
        f"  Counts by error number: {json.dumps(stats['synthetic_edits_by_n_errors'])}",
        "- **ScaLA-sv** `full_train` (`mteb/scala_sv_classification`): correct 0.95, incorrect 0.40;",
        "  incorrect rows are grouped with their source sentence when it is in the split.",
        "",
        "## Train source counts",
        "",
    ]
    lines += [f"- {k}: {v}" for k, v in sorted(src_counts.items())]
    lines += ["", f"seed: {args.seed}; target_size: {args.target_size}; dev_fraction: {args.dev_fraction}; "
              f"dev_min_groups: {args.dev_min_groups}; multi_edit_variants: {args.multi_edit_variants}; "
              f"definite_weight: {args.definite_weight}", ""]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(description="Build the Swedish grammaticality training set.")
    p.add_argument("--output_dir", type=Path, default=here / "data")
    p.add_argument("--toy_train", type=Path, default=here.parent / "repo" / "data" / "train.jsonl")
    p.add_argument(
        "--toy_test",
        type=Path,
        default=here.parent / "repo" / "data" / "test.jsonl",
        help="Official toy test; texts are used only to drop train leaks (not as labels).",
    )
    p.add_argument("--seed", type=int, default=0)
    p.add_argument(
        "--target_size",
        type=int,
        default=40000,
        help="Target train rows. Default 40000 is slightly below the real-data pool "
        "(DaLAJ 2.0 + ScaLA ≈ 43k), so Wikipedia text is not mixed in unless you "
        "raise this value.",
    )
    p.add_argument(
        "--max_rows",
        type=int,
        default=0,
        help="If >0, load at most this many rows from each of DaLAJ and ScaLA "
        "(for smoke tests). 0 means the full splits.",
    )
    p.add_argument(
        "--no_synthetic",
        action="store_true",
        default=False,
        help="Skip Wikipedia and rule-based corruptions; train on DaLAJ 2.0 + ScaLA only.",
    )
    p.add_argument(
        "--dalaj_version",
        choices=("2", "1"),
        default="2",
        help="Prefer 2 (DaLAJ-GED-Superlim 2.0). 1 is the older SuperLim DaLAJ split.",
    )
    p.add_argument("--min_words", type=int, default=5)
    p.add_argument("--max_words", type=int, default=25)
    p.add_argument("--wiki_dataset", default="wikimedia/wikipedia")
    p.add_argument("--wiki_config", default="20231101.sv")
    p.add_argument("--wiki_pool_size", type=int, default=40000)
    p.add_argument("--min_wiki_sentences", type=int, default=8000)
    p.add_argument("--max_wiki_articles", type=int, default=200000)
    p.add_argument("--max_errors", type=int, default=3)
    p.add_argument(
        "--target_scheme",
        choices=("graded", "binary"),
        default="graded",
        help="graded (run 2): 0.95 / 0.40 / 0.20 / 0.10 by error count, DaLAJ same-sentence pairs, "
        "synthetic 1-3 edits. binary (run 1, v5 behaviour): correct 0.95, incorrect 0.40, "
        "all DaLAJ + ScaLA rows unpaired. The two schemes are never mixed.",
    )
    p.add_argument(
        "--multi_edit_variants",
        type=int,
        default=3,
        help="graded only: max different 2-error and 3-error versions per COCTAILL sentence "
        "(each from a different set of non-overlapping edit sites). Each sentence also gets "
        "one 1-error version, so at most 1 + 2*N corrupted versions per sentence.",
    )
    p.add_argument(
        "--definite_weight",
        type=float,
        default=0.25,
        help="graded only, 2- and 3-error versions: relative sampling weight of a 'definite' "
        "site (other rules have weight 1). Default 0.25, so a definite site is four times "
        "less likely to be tried early. A 2- or 3-error version may also use 'definite' at "
        "most once. 1-error versions are unchanged (uniform, no cap).",
    )
    p.add_argument(
        "--dev_groups_from",
        type=Path,
        default=None,
        help="graded only: take the dev groups from an earlier dev_pairs.jsonl instead of drawing them.",
    )
    p.add_argument(
        "--subclause_negation",
        action="store_true",
        default=False,
        help="graded only (run 3): also make 'eftersom jag inte har' -> 'eftersom jag har inte' "
        "edits. Off by default so runs 1 and 2 rebuild unchanged.",
    )
    p.add_argument(
        "--drop_pure_lexical",
        action="store_true",
        default=False,
        help="graded only: drop DaLAJ pairs whose error_label is exactly 'L' (lexical). "
        "Off by default; switch on if the manual review finds lexical paste-backs often read badly.",
    )
    p.add_argument(
        "--dev_fraction",
        type=float,
        default=0.05,
        help="graded only: share of same-sentence groups held out in dev_pairs.jsonl, "
        "stratified by the group's highest error count.",
    )
    p.add_argument(
        "--dev_min_groups",
        type=int,
        default=10,
        help="graded only: at least this many dev groups per error-count stratum "
        "(capped at half the stratum), so the rare 3-error groups give a usable dev count.",
    )
    p.add_argument("--push_to_hub", action="store_true", default=False)
    p.add_argument("--hub_repo_id", default="")
    p.add_argument("--hub_private", action="store_true", default=False)
    return p.parse_args()


def print_polarity_samples(train: list[dict], per_side: int = 3) -> None:
    """Print a few correct/incorrect rows per source so label direction can be checked."""
    for src in ("dalaj_ged_superlim_2", "dalaj_1", "scala_sv"):
        rows = [r for r in train if r["source"] == src]
        if not rows:
            continue
        n_high = sum(r["score"] >= 0.7 for r in rows)
        n_low = len(rows) - n_high
        goods = [r for r in rows if r["score"] >= 0.7][:per_side]
        poors = [r for r in rows if r["score"] < 0.7][:per_side]
        print(
            f"Polarity check ({src}): {n_high} high-score / {n_low} low-score of {len(rows)}",
            flush=True,
        )
        for r in goods + poors:
            text = " ".join(str(r["text"]).split())
            if len(text) > 180:
                text = text[:180] + "…"
            expected = "high≈1 (correct)" if r["score"] >= 0.7 else "low≈0 (incorrect)"
            print(
                f"  score={r['score']:.2f} ({expected}) error={r.get('error')!r} text={text}",
                flush=True,
            )


def main_graded(args, rng: random.Random, val_rows: list[dict], blocked: set[str]) -> None:
    if args.dalaj_version != "2":
        raise SystemExit("--target_scheme graded needs DaLAJ 2.0 (its meta holds the error spans).")
    train, dev, pairs, stats = build_graded(args, rng, blocked)
    rng.shuffle(train)
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "train.jsonl", train)
    write_jsonl(out / "val.jsonl", val_rows)
    write_jsonl(out / "dev_pairs.jsonl", dev)
    write_jsonl(out / "dalaj_pairs.jsonl", pairs)
    write_graded_card(out / "README.md", args, train, dev, val_rows, stats)
    stats.update(
        {
            "target_scheme": "graded",
            "targets": {str(k): v for k, v in GRADED_TARGETS.items()},
            "n_train": len(train),
            "n_dev_pairs": len(dev),
            "n_val": len(val_rows),
            "train_sources": dict(Counter(r["source"] for r in train)),
            "seed": args.seed,
            "target_size": args.target_size,
            "dev_fraction": args.dev_fraction,
            "no_synthetic": args.no_synthetic,
            "max_rows": args.max_rows,
            "max_errors": args.max_errors,
        }
    )
    (out / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"Wrote train.jsonl, val.jsonl, dev_pairs.jsonl, dalaj_pairs.jsonl, README.md to {out}")
    if args.push_to_hub:
        if not args.hub_repo_id:
            raise SystemExit("--push_to_hub requires --hub_repo_id")
        from datasets import Dataset, DatasetDict

        DatasetDict(
            {
                "train": Dataset.from_list(train),
                "dev_pairs": Dataset.from_list(dev),
                "validation": Dataset.from_list(val_rows),
            }
        ).push_to_hub(args.hub_repo_id, private=args.hub_private)
        print(f"Pushed to {args.hub_repo_id}")


def main() -> None:
    args = parse_args()
    _check_detokenize()
    if args.max_rows <= 0 and not (20000 <= args.target_size <= 40000):
        print(f"Warning: --target_size {args.target_size} is outside the planned 20–40k range.", flush=True)
    rng = random.Random(args.seed)

    val_rows = load_toy_train_as_val(args.toy_train)
    print(f"Validation (toy train only): {len(val_rows)} rows", flush=True)
    blocked = leak_texts([args.toy_test, args.toy_train])
    print(f"Leak filter: {len(blocked)} normalized toy-test + toy-train texts", flush=True)

    if args.target_scheme == "graded":
        main_graded(args, rng, val_rows, blocked)
        return

    # --- binary scheme: unchanged v5 path (run 1) ---
    train: list[dict] = []

    if args.dalaj_version == "2":
        print("Loading DaLAJ-GED-Superlim 2.0 train…", flush=True)
        try:
            dalaj = load_dalaj_v2_train(args.max_rows)
            source = "dalaj_ged_superlim_2"
        except SystemExit as exc:
            print(f"DaLAJ 2.0 failed ({exc}); falling back to DaLAJ 1.0.", flush=True)
            dalaj = load_dalaj_v1_train()
            source = "dalaj_1"
    else:
        print("Loading DaLAJ 1.0 train (explicit --dalaj_version 1)…", flush=True)
        dalaj = load_dalaj_v1_train()
        source = "dalaj_1"
    print(f"  {len(dalaj)} rows", flush=True)
    for row in dalaj:
        good = row["correct"]
        train.append(
            make_record(
                f"{source}-{row['id_suffix']}",
                row["text"],
                0.95 if good else 0.40,
                source,
                row["error"],
                f"{source}-{row['id_suffix']}",
            )
        )

    print("Loading ScaLA-sv full_train…", flush=True)
    scala = load_scala_full_train(args.max_rows)
    print(f"  {len(scala)} rows", flush=True)
    for row in scala:
        good = row["correct"]
        train.append(
            make_record(
                f"scala-{row['id_suffix']}",
                row["text"],
                0.95 if good else 0.40,
                "scala_sv",
                row["error"],
                f"scala-{row['id_suffix']}",
            )
        )

    if args.no_synthetic:
        print("Skipping synthetic data (--no_synthetic).", flush=True)
    else:
        remaining = max(args.target_size - len(train), 0)
        n_pairs = remaining // 2
        print(f"Need ~{n_pairs} synthetic pairs to approach {args.target_size}.", flush=True)
        if n_pairs:
            print("Collecting Wikipedia sentences…", flush=True)
            pool = load_wiki_sentences(args, rng)
            print(f"  pool of {len(pool)} clean sentences", flush=True)
            used = 0
            for sent in pool:
                if used >= n_pairs:
                    break
                n_err = min(rng.choice([1, 1, 1, 2, 2, 3]), args.max_errors)
                result = apply_corruptions(sent, rng, n_err)
                if result is None:
                    continue
                poor, errors = result
                gid = f"syn-{used}"
                train.append(make_record(f"syn-{used}-good", sent, score_for_errors(0, rng), "wikipedia_clean", "", gid))
                train.append(
                    make_record(
                        f"syn-{used}-poor",
                        poor,
                        score_for_errors(len(errors), rng),
                        "synthetic_corruption",
                        "; ".join(errors),
                        gid,
                    )
                )
                used += 1
            print(f"  added {used} synthetic pairs", flush=True)
            if used < n_pairs * 0.8:
                print(
                    f"Warning: only {used}/{n_pairs} synthetic pairs could be created. "
                    "The conservative rules only fire on known lists; "
                    "--no_synthetic uses real data only.",
                    flush=True,
                )

    train, n_dropped = drop_leaks(train, blocked)
    print(f"Dropped {n_dropped} train rows that leaked toy-test or toy-train text.", flush=True)
    print_polarity_samples(train)

    if len(train) > args.target_size:
        train = subsample_groups(train, args.target_size, rng)

    rng.shuffle(train)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(args.output_dir / "train.jsonl", train)
    write_jsonl(args.output_dir / "val.jsonl", val_rows)
    write_dataset_card(args.output_dir / "README.md", args, train, val_rows, n_dropped)
    stats = {
        "n_train": len(train),
        "n_val": len(val_rows),
        "n_dropped_leaks": n_dropped,
        "train_sources": dict(Counter(r["source"] for r in train)),
        "train_labels": dict(Counter(r["label"] for r in train)),
        "seed": args.seed,
        "target_size": args.target_size,
        "no_synthetic": args.no_synthetic,
        "dalaj_version": args.dalaj_version,
        "max_rows": args.max_rows,
        "target_scheme": args.target_scheme,
    }
    (args.output_dir / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print(f"Wrote {args.output_dir / 'train.jsonl'}, {args.output_dir / 'val.jsonl'}, {args.output_dir / 'README.md'}")

    if args.push_to_hub:
        if not args.hub_repo_id:
            raise SystemExit("--push_to_hub requires --hub_repo_id")
        from datasets import Dataset, DatasetDict

        DatasetDict(
            {"train": Dataset.from_list(train), "validation": Dataset.from_list(val_rows)}
        ).push_to_hub(args.hub_repo_id, private=args.hub_private)
        print(f"Pushed to {args.hub_repo_id}")


if __name__ == "__main__":
    main()
