"""Evaluate a parsed expression to a float plus a display string."""

from __future__ import annotations

import math
import re
import statistics
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

from .parser import CalcError, parse

MAX_FACTORIAL = 170  # 171! no longer fits in a float
MAX_COMBINATORICS_N = 1000
SIGNIFICANT_DIGITS = 12
# sin/cos/tan in radians: a result this close to zero, relative to the angle, is
# rounding noise (sin(pi), sin(100pi)); the error of x*pi grows with x
TRIG_ZERO = 1e-15

# exact values at multiples of 90 degrees, keyed by angle mod 360
_SIN_DEG = {0: 0.0, 90: 1.0, 180: 0.0, 270: -1.0}
_COS_DEG = {0: 1.0, 90: 0.0, 180: -1.0, 270: 0.0}


def _checked(v: float) -> float:
    if math.isnan(v):
        raise CalcError("domain")
    if math.isinf(v):
        raise CalcError("too_big")
    return v


def _whole(v: float) -> int:
    """`v` as an int, or CalcError('domain') when it has a fractional part."""
    if not float(v).is_integer():
        raise CalcError("domain")
    return int(v)


def _arity(name: str, args: list, low: int, high: int | None = None) -> None:
    high = low if high is None else high
    if not low <= len(args) <= high:
        raise CalcError("syntax")


class _Evaluator:
    def __init__(self, degrees: bool, ans: float | None):
        self.degrees = degrees
        self.ans = ans

    def run(self, node) -> float:
        return _checked(self.node(node))

    def node(self, node) -> float:
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "const":
            return math.pi if node[1] == "pi" else math.e
        if kind == "ans":
            if self.ans is None:
                raise CalcError("no_ans")
            return float(self.ans)
        if kind == "neg":
            return -self.run(node[1])
        if kind == "post":
            return self.postfix(node[1], self.run(node[2]))
        if kind == "bin":
            return self.binary(node[1], self.run(node[2]), self.run(node[3]))
        if kind == "call":
            return self.call(node[1], [self.run(a) for a in node[2]])
        raise CalcError("syntax")

    # ---- operators ----

    def binary(self, op: str, a: float, b: float) -> float:
        if op == "+":
            return _checked(a + b)
        if op == "-":
            return _checked(a - b)
        if op == "*":
            return _checked(a * b)
        if op == "/":
            if b == 0:
                raise CalcError("domain")
            return _checked(a / b)
        # '^': math.pow raises ValueError for 0^-1, OverflowError for 9^9^9
        if a < 0 and not b.is_integer():
            return _checked(_odd_root_power(a, b))
        return _checked(math.pow(a, b))

    def postfix(self, op: str, v: float) -> float:
        if op == "%":
            return v / 100
        n = _whole(v)
        if n < 0:
            raise CalcError("domain")
        if n > MAX_FACTORIAL:
            raise CalcError("too_big")
        return float(math.factorial(n))

    # ---- functions ----

    def call(self, name: str, args: list[float]) -> float:
        if name in ("mean", "stdevp"):
            return _checked(statistics.fmean(args) if name == "mean" else statistics.pstdev(args))
        if name == "stdev":
            if len(args) < 2:
                raise CalcError("domain")
            return _checked(statistics.stdev(args))
        if name == "round":
            _arity(name, args, 1, 2)
            return _round_half_up(args[0], _whole(args[1]) if len(args) == 2 else 0)
        if name == "root":
            _arity(name, args, 2)
            return _root(_whole(args[0]), args[1])
        if name in ("nPr", "nCr"):
            _arity(name, args, 2)
            return _combinatorics(name, args[0], args[1])
        _arity(name, args, 1)
        x = args[0]
        if name in ("sin", "cos", "tan"):
            return self.trig(name, x)
        if name in ("asin", "acos", "atan"):
            r = getattr(math, name)(x)
            return math.degrees(r) if self.degrees else r
        if name == "sqrt":
            return math.sqrt(x)
        if name == "exp":
            return _checked(math.exp(x))
        if name == "ln":
            return math.log(x)
        if name == "log":
            return math.log10(x)
        return abs(x)  # 'abs'; the parser admits no other names

    def trig(self, name: str, x: float) -> float:
        if self.degrees:
            r = x % 360
            if r == 360:  # -1e-15 % 360 rounds up to 360.0
                r = 0.0
            if r % 90 == 0:
                s, c = _SIN_DEG[int(r)], _COS_DEG[int(r)]
                if name == "sin":
                    return s
                if name == "cos":
                    return c
                if c == 0:
                    raise CalcError("domain")
                return s / c
            x = math.radians(x)
        v = getattr(math, name)(x)
        return 0.0 if abs(v) < TRIG_ZERO * max(1.0, abs(x)) else v


def _odd_root_power(a: float, b: float) -> float:
    """A negative base with a fractional exponent p/q has a real value when q is odd,
    like Desmos: (-8)^(1/3) = -2, (-8)^(2/3) = 4. Otherwise it is undefined."""
    f = Fraction(b).limit_denominator(1000)
    if float(f) != b or f.denominator % 2 == 0:
        raise CalcError("domain")
    magnitude = math.pow(-a, b)
    return -magnitude if f.numerator % 2 else magnitude


def _root(n: int, x: float) -> float:
    if n == 0:
        raise CalcError("domain")
    if x < 0:
        if n % 2 == 0:
            raise CalcError("domain")
        return -math.pow(-x, 1 / n)
    return math.pow(x, 1 / n)


def _round_half_up(x: float, places: int) -> float:
    """round(2.5) = 3 and round(-2.5) = -3, unlike Python's banker's rounding."""
    if places > 15:
        return x
    if places < -308:
        return 0.0
    q = Decimal(1).scaleb(-places)
    # a float has at most 309 integer digits; 28-digit default precision overflows quantize
    with localcontext() as ctx:
        ctx.prec = 400
        return float(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP))


def _combinatorics(name: str, n_value: float, r_value: float) -> float:
    n, r = _whole(n_value), _whole(r_value)
    if n < 0 or r < 0:
        raise CalcError("domain")
    if n > MAX_COMBINATORICS_N:
        raise CalcError("too_big")
    if r > n:
        raise CalcError("domain")
    exact = math.perm(n, r) if name == "nPr" else math.comb(n, r)
    return float(exact)  # OverflowError when it does not fit a float


def display(v: float) -> str:
    """At most 12 significant digits: 0.1+0.2 shows 0.3; 1e+20 is written 1e20
    and 1e-07 is written 1e-7."""
    if v == 0:
        return "0"
    return re.sub(r"e\+?(-?)0*(\d)", r"e\1\2", f"{v:.{SIGNIFICANT_DIGITS}g}")


def evaluate(text: str, *, degrees: bool = True, ans: float | None = None) -> dict:
    """Calculate `text`. Returns {'value': float, 'display': str} or raises CalcError."""
    tree = parse(text)
    try:
        value = _Evaluator(degrees, ans).run(tree)
    except (ZeroDivisionError, ValueError, statistics.StatisticsError):
        raise CalcError("domain") from None
    except OverflowError:
        raise CalcError("too_big") from None
    value = 0.0 if value == 0 else value  # no -0
    return {"value": value, "display": display(value)}
