"""A local extractive assistant. It selects policy text, not generated facts."""

from app.services.checker import STOP_WORDS, split_claims, tokens

QUESTION_WORDS = frozenset(
    "i me my us what when where why how who which please tell about policy "
    "could would should there any get have has if much long allowed eligible".split()
)
ALIASES = {
    "returns": "return", "returning": "return", "returned": "return",
    "refunds": "refund", "refunded": "refund", "refundable": "refund",
    "shipping": "delivery", "ship": "delivery", "delivered": "delivery",
    "cancellation": "cancel", "canceled": "cancel", "cancelled": "cancel",
    "subscriptions": "subscription", "payments": "payment", "cards": "card",
    "items": "item", "trials": "trial", "costs": "cost", "price": "cost",
    "pricing": "cost", "prices": "cost", "help": "support",
}


def topic_words(text: str) -> set[str]:
    return {ALIASES.get(word, word) for word in tokens(text)
            if word.isalpha() and word not in STOP_WORDS and word not in QUESTION_WORDS}


def answer_question(reference: str, question: str) -> tuple[str, list[str]]:
    query = topic_words(question)
    ranked = []
    for index, statement in enumerate(split_claims(reference)):
        overlap = query & topic_words(statement)
        if overlap:
            ranked.append((len(overlap), index, statement))
    if not ranked:
        return ("I couldn't find a relevant statement in this policy. "
                "Try a more specific question or contact the support team.", [])
    ranked.sort(key=lambda item: (-item[0], item[1]))
    best = ranked[0][0]
    selected = sorted([item for item in ranked if item[0] >= best * 0.6][:3], key=lambda item: item[1])
    evidence = [item[2] for item in selected]
    return "\n".join(statement + "." for statement in evidence), evidence
