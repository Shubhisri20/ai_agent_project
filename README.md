# PolicyLens — Policy assistant and answer checker

A small FastAPI project with an HTML, CSS, and JavaScript frontend for asking
policy questions and checking an AI answer against a reference policy.
Each sentence-level claim receives a verdict, supporting or conflicting evidence
when found, and a reason. The matching engine is rule-based and runs locally;
no API keys, external model calls, or database are needed. Python 3.10+ required.

## Quick start (PowerShell)

Run these commands from the project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Using the virtual environment's Python directly avoids PowerShell activation
policy issues. For runtime-only dependencies, install `requirements.txt`.
Dependency ranges are declared in these files; they are not an exact lockfile.

Open **http://127.0.0.1:8000/** to use the frontend. No separate frontend server,
Node installation, API key, or paid service is required.

Open **http://127.0.0.1:8000/docs** to try the API directly:
expand an endpoint, click **Try it out**, edit the example, and execute.
Alternative documentation is at `/redoc`; the OpenAPI schema is at `/openapi.json`.

## Add a policy and ask a question

1. Save your reference document in the project's **`policies/`** folder as a
   UTF-8 `.txt` or `.md` file. Two fictional examples are included:
   `retail_returns.txt` and `software_subscription.txt`.
2. Open the frontend and click the refresh button beside **Your policy library**.
   Select your document and review its preview. New and edited files are read
   without restarting the server.
3. In **Ask the policy**, enter a customer question such as
   "Can gift cards be refunded?" The assistant selects relevant sentences from
   the selected policy and displays them with the checker's verdicts.
4. In **Check an answer**, paste an answer from any AI or use the supported,
   unsupported, and mixed example buttons. Each sentence gets a verdict,
   an explanation, and reference evidence when available.

**The assistant is deterministic and extractive, not an LLM.** It ranks sentences
by shared topic words plus a small synonym list and returns up to three original
sentences. If nothing matches, it reports that no relevant statement was found;
that message is not scored as a policy claim. Each question is independent.
The standalone checker remains the core assessment deliverable. Extracted
answers usually score as supported because they copy the source; this does not
prove that they fully or correctly address the customer's question.

Only top-level `.txt` and `.md` files are read. PDF/Word documents, nested
directories, hidden files, and symbolic links are not supported. Markdown is
treated as plain text; short sentences with one policy fact per line work best.
Files must contain recognizable text, at most 50,000 characters / 500 statements,
and no more than 200,000 encoded bytes. Documents are not uploaded or sent to
external services. The UI and API expose files you place in this folder to
visitors of this app; this is a local assessment app with no authentication.

## Project structure

```text
app/
  main.py                 # Application factory and router registration
  cli.py                  # Command-line interface
  api/routes/
    checker.py            # POST /api/v1/check
    health.py             # GET /health
    policies.py           # Policy library, questions, and folder-backed checks
  schemas/checker.py      # Pydantic request and response contracts
  schemas/policies.py     # Policy and question contracts
  services/checker.py     # Independent matching logic (standard library only)
  services/assistant.py   # Local extractive question answering
  services/policies.py    # Bounded reads from the policy folder
static/
  index.html              # Customer and checker frontend
  styles.css              # Responsive styling
  app.js                  # Browser interactions and API requests
policies/
  retail_returns.txt      # Fictional example reference
  software_subscription.txt
tests/
  test_checker.py          # Matching and CLI regression tests
  test_api.py              # API examples, validation, health, and documentation
  test_policies.py         # Folder access, local assistant, and frontend serving
checker.py                # Compatibility entry point for the original CLI
examples.py               # Five original assessment cases
requirements.txt          # Runtime dependencies
requirements-dev.txt      # Runtime plus test dependencies
pyproject.toml            # Pytest configuration
```

The route accepts validated input, calls the service, and constructs a typed
response. The service has no FastAPI dependency and can be used directly.
The layout follows FastAPI's [multi-file application guide](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
and the API tests use its [TestClient testing pattern](https://fastapi.tiangolo.com/tutorial/testing/).

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Returns `{"status": "ok"}` |
| POST | `/api/v1/check` | Checks claims and returns evidence and counts |
| GET | `/api/v1/policies` | Lists available policy files |
| GET | `/api/v1/policies/{policy_id}` | Returns a policy's text |
| POST | `/api/v1/ask` | Selects policy sentences to answer a question |
| POST | `/api/v1/check-policy` | Checks an answer against a file in the policy folder |

Ask request (`POST /api/v1/ask`):

```json
{
  "policy_id": "retail_returns.txt",
  "question": "Can gift cards be refunded?"
}
```

The response includes `policy_id`, `answer`, `matched`, `evidence`, and a `check`
object containing claim verdicts and summary counts. Questions must be nonblank
and no more than 2,000 characters. Missing files return `404`; invalid documents
or input return `422`; unreadable files return `503`.

To check a separate answer using the selected file (`POST /api/v1/check-policy`):

```json
{
  "policy_id": "retail_returns.txt",
  "answer": "Gift cards can be refunded."
}
```

Original text-based checker request (`POST /api/v1/check`):

```json
{
  "reference": "Delivery takes 5 days.",
  "answer": "Delivery takes 2 days."
}
```

Example response (`200 OK`):

```json
{
  "claims": [
    {
      "claim": "Delivery takes 2 days",
      "verdict": "contradicted",
      "evidence": "Delivery takes 5 days",
      "reason": "The same statement gives a different number in the reference."
    }
  ],
  "summary": {
    "supported": 0,
    "not_supported": 0,
    "uncertain": 0,
    "contradicted": 1
  }
}
```

Call it from a second PowerShell terminal while the server runs:

```powershell
$payload = @{
    reference = "Delivery takes 5 days."
    answer = "Delivery takes 2 days."
} | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/check -Method Post -ContentType "application/json" -Body $payload | ConvertTo-Json -Depth 6
```

Both fields are required strings; unknown fields are rejected. The reference
must contain recognizable text. The API accepts at most 50,000 reference
characters / 500 statements and 10,000 answer characters / 100 claims to bound
comparison work. Invalid input returns FastAPI's `422` validation response
with a `detail` array. An empty answer is valid and returns no claims and zero
counts. These API limits do not apply to the standalone Python function or CLI.

## Tests and standalone usage

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe examples.py
.\.venv\Scripts\python.exe checker.py --reference "Delivery takes 5 days." --answer "Delivery takes 2 days."
.\.venv\Scripts\python.exe -m app.cli --reference-file policy.txt --answer-file answer.txt
```

The CLI reads UTF-8 text files. The original `python checker.py` entry point
and `from checker import check_answer` remain usable. For new Python code:

```python
from app.services.checker import check_answer

results = check_answer("Delivery takes 5 days.", "Delivery takes 2 days.")
```

The original service tests can also run with
`python -m unittest tests.test_checker -v`. Use pytest for the full suite,
including HTTP tests. Browser interactions use only same-origin API requests,
and returned policy/answer text is rendered as text, not executable HTML.

## How it works

1. Split the reference and answer at sentences, semicolons, and line breaks.
2. Normalize case, whitespace, common negative contractions, and sentence punctuation.
3. Mark equal token sequences as `supported`.
4. Mark otherwise identical statements with different numbers or opposite `not`
   negation as `contradicted`. A reference containing both a match and such a
   conflict produces `uncertain`.
5. For remaining claims, find a reference statement sharing at least two content
   tokens and 40% of the claim's unique content tokens. Mark it `uncertain` and
   show that statement for review. Otherwise return `not_supported`.

The overlap threshold is a simple, uncalibrated heuristic, not a probability.
`not_supported` means this checker did not find evidence, not that the claim is
false. An empty answer returns an empty list; an empty reference is an error.
The CLI also includes verdict counts. Its exit status indicates successful
execution, not whether the answer was supported.

## Original examples

`examples.py` contains a fictional retail policy and five cases:

| Case | Expected verdicts |
| --- | --- |
| Exact return-policy statement | supported |
| Invented loyalty reward | not_supported |
| Correct refund detail, approximate delivery time, invented reward | supported, uncertain, not_supported |
| Changed delivery time and reversed gift-card rule | contradicted, contradicted |
| Unrelated claim about the moon | not_supported |

Tests cover these cases, evidence selection, omitted qualifications, compound
claims, inconsistent references, word order, currency, decimals, empty inputs,
and the file-based CLI.

## Where it gets things wrong

This is an explainable rule-based baseline, not a general semantic fact checker.

- The local assistant retrieves matching sentences without understanding the
  full question. Shared words can select irrelevant or incomplete passages, and
  synonyms outside its small list can be missed. A supported extracted answer
  can still fail to answer the question. No completeness score is claimed.
- Valid paraphrases can become `uncertain` or `not_supported`. For example,
  "Shipping requires five working days" is not understood as equivalent to
  "Standard delivery takes 5 business days."
- A sentence can contain multiple claims. Those claims receive one combined
  verdict; conjunctions are not reliably decomposed into atomic claims.
- Cross-sentence conditions, headings, pronouns, sarcasm, and quoted statements
  are not understood. An exact match can therefore be misleading when context
  changes its meaning. The reference itself is assumed to be authoritative.
- Contradictions are recognized only for minimal number/negation pairs. Numeric
  ranges and logic are not understood, so even that rule can misclassify claims.
- Sentence splitting is basic: abbreviations and complex tables may split badly.
  This implementation targets English; other scripts are not reliably tokenized.
- It does not flag missing required facts. That needs an explicit list of what
  the customer question requires; not every policy fact belongs in every answer.

A next step would be evaluating semantic entailment on a labeled set with
paraphrases, exceptions, and contradictions, while retaining source evidence
and an uncertain verdict for human review. This project intentionally makes its
limited matching rules visible so its output can be explained during assessment.
