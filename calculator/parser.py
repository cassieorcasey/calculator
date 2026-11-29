"""Tokenizer and recursive-descent parser for calculator expressions.

Grammar, weakest binding first:

    expr    := term (('+' | '-') term)*
    term    := unary (('*' | '/') unary | <implicit> unary)*
    unary   := ('-' | '+') unary | power
    power   := postfix ('^' unary)?
    postfix := primary ('!' | '%')*
    primary := number | 'pi' | 'e' | 'ans' | '(' expr ')'
             | name '(' expr (',' expr)* ')'

Implicit multiplication happens when a factor is followed by '(', a name or a
constant (2π, 3(4+1), 2sin(30)), never by a number. '^' is right-associative
and its exponent may carry a sign (2^-1).

Nodes are plain tuples:
    ('num', float) ('const', 'pi' | 'e') ('ans',) ('neg', node)
    ('bin', op, left, right) ('post', '!' | '%', node) ('call', name, [args])
"""

from __future__ import annotations

MAX_LENGTH = 200
MAX_DEPTH = 50

FUNCTIONS = frozenset(
    {
        "sin", "cos", "tan", "asin", "acos", "atan",
        "sqrt", "root", "exp", "ln", "log",
        "abs", "round", "mean", "stdev", "stdevp", "nPr", "nCr",
    }
)
CONSTANTS = {"pi": "pi", "π": "pi", "e": "e"}

# symbols typed from the keypad mean the same as their keyboard spelling
_SYMBOLS = {
    "+": "+", "-": "-", "−": "-", "*": "*", "×": "*", "/": "/", "÷": "/",
    "^": "^", "!": "!", "%": "%", "(": "(", ")": ")", ",": ",",
}


class CalcError(Exception):
    """A calculation that cannot be done. `code` says why:
    'syntax', 'domain', 'too_big' or 'no_ans'."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


Token = tuple  # ('num', float) | ('name', str) | ('op', str)


def tokenize(text: str) -> list[Token]:
    if len(text) > MAX_LENGTH:
        raise CalcError("syntax")
    tokens: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch.isdigit() or ch == ".":
            j = i
            while j < n and (text[j].isdigit() or text[j] == "."):
                j += 1
            raw = text[i:j]
            if raw.count(".") > 1 or raw == ".":
                raise CalcError("syntax")
            tokens.append(("num", float(raw)))
            i = j
        elif ch == "π":
            tokens.append(("name", "π"))
            i += 1
        elif ch == "√":
            tokens.append(("name", "sqrt"))
            i += 1
        elif ch.isalpha():
            j = i
            while j < n and text[j].isascii() and text[j].isalpha():
                j += 1
            if j == i:
                raise CalcError("syntax")
            tokens.extend(("name", w) for w in _split_names(text[i:j]))
            i = j
        elif ch in _SYMBOLS:
            tokens.append(("op", _SYMBOLS[ch]))
            i += 1
        else:
            raise CalcError("syntax")
    return tokens


_NAMES = FUNCTIONS | {"pi", "e", "ans"}


def _split_names(run: str) -> list[str]:
    """Split a run of letters into known names, longest first: 'esin' -> e, sin;
    'exp' stays exp. Keypad presses like e then sin must not merge into one word."""
    if run in _NAMES:
        return [run]
    for size in range(min(len(run), 6), 0, -1):
        head = run[:size]
        if head in _NAMES:
            try:
                return [head, *_split_names(run[size:])]
            except CalcError:
                continue
    raise CalcError("syntax")


class _Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
        self.depth = 0

    def peek(self) -> Token | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> Token:
        tok = self.peek()
        if tok is None:
            raise CalcError("syntax")
        self.pos += 1
        return tok

    def expect(self, op: str) -> None:
        if self.take() != ("op", op):
            raise CalcError("syntax")

    def is_op(self, *ops: str) -> bool:
        tok = self.peek()
        return tok is not None and tok[0] == "op" and tok[1] in ops

    def descend(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError("syntax")

    # ---- grammar ----

    def expr(self):
        node = self.term()
        while self.is_op("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while True:
            if self.is_op("*", "/"):
                op = self.take()[1]
                node = ("bin", op, node, self.unary())
            elif self.starts_implicit():
                node = ("bin", "*", node, self.unary())
            else:
                return node

    def starts_implicit(self) -> bool:
        tok = self.peek()
        return tok is not None and (tok == ("op", "(") or tok[0] == "name")

    def unary(self):
        if self.is_op("-", "+"):
            op = self.take()[1]
            self.descend()
            inner = self.unary()
            self.depth -= 1
            return ("neg", inner) if op == "-" else inner
        return self.power()

    def power(self):
        base = self.postfix()
        if self.is_op("^"):
            self.take()
            self.descend()
            exponent = self.unary()
            self.depth -= 1
            return ("bin", "^", base, exponent)
        return base

    def postfix(self):
        node = self.primary()
        while self.is_op("!", "%"):
            node = ("post", self.take()[1], node)
        return node

    def primary(self):
        tok = self.take()
        kind, value = tok
        if kind == "num":
            return ("num", value)
        if kind == "op" and value == "(":
            self.descend()
            node = self.expr()
            self.depth -= 1
            self.expect(")")
            return node
        if kind == "name":
            if value in CONSTANTS:
                return ("const", CONSTANTS[value])
            if value == "ans":
                return ("ans",)
            if value in FUNCTIONS:
                self.expect("(")
                self.descend()
                args = [self.expr()]
                while self.is_op(","):
                    self.take()
                    args.append(self.expr())
                self.depth -= 1
                self.expect(")")
                return ("call", value, args)
        raise CalcError("syntax")


def parse(text: str):
    """Parse `text` into a syntax tree, or raise CalcError('syntax')."""
    parser = _Parser(tokenize(text))
    if parser.peek() is None:
        raise CalcError("syntax")
    node = parser.expr()
    if parser.peek() is not None:
        raise CalcError("syntax")
    return node
