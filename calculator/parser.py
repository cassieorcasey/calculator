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

# a pasted or typed superscript (2², 10⁻³) is an exponent, not a digit
_SUPERSCRIPT = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
                "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9"}


def tokenize(text: str) -> list[Token]:
    if len(text) > MAX_LENGTH:
        raise CalcError("syntax")
    tokens: list[Token] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in _SUPERSCRIPT or ch == "⁻":
            j = i + 1 if ch == "⁻" else i
            k = j
            while k < n and text[k] in _SUPERSCRIPT:
                k += 1
            if k == j:
                raise CalcError("syntax")
            tokens.append(("op", "^"))
            if ch == "⁻":
                tokens.append(("op", "-"))
            tokens.append(("num", float("".join(_SUPERSCRIPT[c] for c in text[j:k]))))
            i = k
        elif ch.isdigit() or ch == ".":
            j = i
            while j < n and (text[j].isdigit() or text[j] == ".") and text[j] not in _SUPERSCRIPT:
                j += 1
            raw = text[i:j]
            if raw.count(".") > 1 or raw == ".":
                raise CalcError("syntax")
            try:
                value = float(raw)  # Arabic-Indic and full-width digits work
            except ValueError:  # isdigit() is also true for circled digits like ①
                raise CalcError("syntax") from None
            tokens.append(("num", value))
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
        # a run of signs is read in a loop, so it never counts as nesting: --5 is 5
        negative = False
        while self.is_op("-", "+"):
            if self.take()[1] == "-":
                negative = not negative
        node = self.power()
        return ("neg", node) if negative else node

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
