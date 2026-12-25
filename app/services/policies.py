"""Read policy text from one local folder; never accept arbitrary file paths."""

from pathlib import Path

from app.services.checker import split_claims, tokens


class PolicyStore:
    extensions = {".txt", ".md"}

    def __init__(self, directory: Path):
        self.directory = directory.resolve()

    def _path(self, policy_id: str) -> Path:
        if (not policy_id or policy_id.startswith(".")
                or any(character in policy_id for character in '/\\:\x00')):
            raise FileNotFoundError("Policy not found.")
        path = self.directory / policy_id
        if (path.suffix.lower() not in self.extensions or path.is_symlink()
                or path.resolve().parent != self.directory or not path.is_file()):
            raise FileNotFoundError("Policy not found.")
        return path

    def list(self) -> list[dict[str, str]]:
        if not self.directory.exists():
            return []
        documents = []
        for path in sorted(self.directory.iterdir(), key=lambda item: item.name.lower()):
            try:
                self._path(path.name)
            except FileNotFoundError:
                continue
            documents.append({"id": path.name, "name": path.stem.replace("_", " ").replace("-", " ").title()})
        return documents

    def read(self, policy_id: str) -> str:
        path = self._path(policy_id)
        # Bound the read itself as well as the decoded text size.
        with path.open("rb") as file:
            raw = file.read(200_001)
        if len(raw) > 200_000:
            raise ValueError("Policy file is too large. Use at most 50,000 characters.")
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Save this policy as a UTF-8 .txt or .md file.") from exc
        statements = split_claims(text)
        if len(text) > 50_000 or len(statements) > 500:
            raise ValueError("Policy must contain at most 50,000 characters and 500 statements.")
        if not any(tokens(statement) for statement in statements):
            raise ValueError("This policy is empty or contains no recognizable text.")
        return text
