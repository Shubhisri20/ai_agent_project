"""Original example cases. Run with: python examples.py"""

import json

from app.services.checker import check_answer


REFERENCE = """Customers can return unused items within 30 days of delivery.
Refunds are issued to the original payment method.
Standard delivery takes 5 business days.
Gift cards cannot be refunded.
"""

CASES = [
    {
        "name": "supported",
        "answer": "Customers can return unused items within 30 days of delivery.",
        "expected": ["supported"],
    },
    {
        "name": "not supported",
        "answer": "Every purchase earns 100 loyalty points.",
        "expected": ["not_supported"],
    },
    {
        "name": "in between",
        "answer": "Refunds are issued to the original payment method. "
                  "Standard delivery takes about a week. "
                  "Every purchase earns 100 loyalty points.",
        "expected": ["supported", "uncertain", "not_supported"],
    },
    {
        "name": "contradicts the reference",
        "answer": "Standard delivery takes 2 business days. Gift cards can be refunded.",
        "expected": ["contradicted", "contradicted"],
    },
    {
        "name": "off topic",
        "answer": "The moon is made of cheese.",
        "expected": ["not_supported"],
    },
]


if __name__ == "__main__":
    for case in CASES:
        print(json.dumps({"case": case["name"],
                          "claims": check_answer(REFERENCE, case["answer"])}, indent=2))
