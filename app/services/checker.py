"""A conservative, dependency-free baseline for checking answers against a document."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re


STOP_WORDS = frozenset(
    "a an the is are was were be been being to of for in on at by with "
    "and or but it its this that these those we you your our can may must "
    "will do does not".split()
)


@dataclass(frozen=True)
class ClaimVerdict:
    claim: str
    verdict: str
    evidence: str | None
    reason: str


def split_claims(text: str) -> list[str]:
    """Use sentences, semicolons, and lines as approximate claim boundaries.

    A period between digits is kept so decimal numbers aren't split.
    Coordinated statements within a sentence are deliberately kept together.
    """
    parts = re.split(r"[!?;\n]+|(?<!\d)\.|\.(?!\d)", text)
    return [part.strip().lstrip("• ") for part in parts if part.strip()]


def tokens(text: str) -> list[str]:
    text = text.lower().replace("’", "'")
    text = re.sub(r"\bcannot\b", "can not", text)
    text = re.sub(r"\bwon't\b", "will not", text)
    text = re.sub(r"\bcan't\b", "can not", text)
    text = re.sub(r"n't\b", " not", text)
    # Preserve numbers, currency, percentages and comparison symbols.
    return re.findall(r"\d+(?:[.,]\d+)*|[a-z]+(?:'[a-z]+)?|[$€£%<>+=/-]", text)


def _conflict(left: list[str], right: list[str]) -> str | None:
    """Recognize only minimal pairs, avoiding broad semantic guesses."""
    if not left or not right:
        return None
    if ("not" in left) != ("not" in right):
        if [t for t in left if t != "not"] == [t for t in right if t != "not"]:
            return "The same statement has opposite negation in the reference."

    def number_template(items: list[str]) -> list[str]:
        return ["<number>" if t[0].isdigit() else t for t in items]

    if left != right and number_template(left) == number_template(right):
        return "The same statement gives a different number in the reference."
    return None


def check_answer(reference: str, answer: str) -> list[dict]:
    """Return a JSON-serializable verdict for each sentence-level claim.

    Supported means normalized sentence equality, not semantic entailment.
    Not_supported means this checker found no sufficiently related evidence;
    it does not mean the claim is false in the real world.
    """
    if not reference.strip():
        raise ValueError("Reference text must not be empty.")
    passages = [(sentence, tokens(sentence)) for sentence in split_claims(reference)]
    if not passages:
        raise ValueError("Reference text must contain a statement.")
    results = []
    for claim in split_claims(answer):
        claim_tokens = tokens(claim)
        exact = [s for s, ts in passages if ts == claim_tokens and ts]
        conflicts = [(s, reason) for s, ts in passages
                     if (reason := _conflict(claim_tokens, ts))]
        if exact and conflicts:
            result = ClaimVerdict(claim, "uncertain", exact[0] + "; " + conflicts[0][0],
                                  "The reference contains both a match and a conflicting statement.")
        elif exact:
            result = ClaimVerdict(claim, "supported", exact[0],
                                  "The claim matches a reference statement after basic normalization.")
        elif conflicts:
            result = ClaimVerdict(claim, "contradicted", conflicts[0][0], conflicts[0][1])
        else:
            content = set(claim_tokens) - STOP_WORDS
            best_sentence = None
            best_score = 0.0
            for sentence, sentence_tokens in passages:
                shared = content & (set(sentence_tokens) - STOP_WORDS)
                score = len(shared) / len(content) if content else 0.0
                # Require two shared content words to reduce accidental matches.
                if len(shared) >= 2 and score >= 0.4 and score > best_score:
                    best_sentence, best_score = sentence, score
            if best_sentence is not None:
                result = ClaimVerdict(claim, "uncertain", best_sentence,
                                      "Related wording was found, but it does not establish the whole claim.")
            else:
                result = ClaimVerdict(claim, "not_supported", None,
                                      "No matching or sufficiently related reference statement was found.")
        results.append(asdict(result))
    return results

