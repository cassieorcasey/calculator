"""A small scientific calculator: its own parser, no eval."""

from .evaluate import evaluate
from .parser import CalcError, parse

__all__ = ["CalcError", "evaluate", "parse"]
