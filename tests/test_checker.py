import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from app.services.checker import check_answer, split_claims
from examples import CASES, REFERENCE


class CheckerTests(unittest.TestCase):
    def test_example_cases(self):
        for case in CASES:
            with self.subTest(case=case["name"]):
                actual = check_answer(REFERENCE, case["answer"])
                self.assertEqual([item["verdict"] for item in actual], case["expected"])
                for item in actual:
                    if item["verdict"] in {"supported", "contradicted"}:
                        self.assertIn(item["evidence"], REFERENCE)

    def test_qualification_is_not_discarded(self):
        result = check_answer("Returns are free for premium members.", "Returns are free.")
        self.assertEqual(result[0]["verdict"], "uncertain")

    def test_partial_sentence_is_not_fully_supported(self):
        result = check_answer("Returns are free.", "Returns are free and refunds are instant.")
        self.assertEqual(result[0]["verdict"], "uncertain")

    def test_conflicting_reference_is_uncertain(self):
        result = check_answer("Delivery takes 5 days. Delivery takes 2 days.",
                              "Delivery takes 5 days.")
        self.assertEqual(result[0]["verdict"], "uncertain")

    def test_word_order_and_currency_are_preserved(self):
        for reference, answer in [("Customers pay sellers.", "Sellers pay customers."),
                                  ("Shipping costs $5.", "Shipping costs €5.")]:
            with self.subTest(answer=answer):
                self.assertNotEqual(check_answer(reference, answer)[0]["verdict"], "supported")

    def test_decimal_and_sentence_boundaries(self):
        self.assertEqual(split_claims("Fee is $2.50. Returns are free; Keep the receipt!"),
                         ["Fee is $2.50", "Returns are free", "Keep the receipt"])

    def test_empty_inputs(self):
        self.assertEqual(check_answer(REFERENCE, ""), [])
        with self.assertRaises(ValueError):
            check_answer("  ", "An answer.")

    def test_cli_reads_files_and_returns_json(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "reference.txt"
            answer = Path(directory) / "answer.txt"
            reference.write_text(REFERENCE, encoding="utf-8")
            answer.write_text(CASES[0]["answer"], encoding="utf-8")
            process = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parents[1] / "checker.py"),
                 "--reference-file", str(reference), "--answer-file", str(answer)],
                capture_output=True, text=True, check=True,
            )
        self.assertEqual(json.loads(process.stdout)["summary"], {"supported": 1})


if __name__ == "__main__":
    unittest.main()
