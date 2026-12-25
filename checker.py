"""Compatibility entry point; implementation lives in app.services.checker."""

from app.cli import main
from app.services.checker import check_answer, split_claims

__all__ = ["check_answer", "split_claims"]

if __name__ == "__main__":
    main()
