import pytest

from calculator import CalcError
from calculator.parser import parse


def test_precedence_and_associativity():
    assert parse("1+2*3") == ("bin", "+", ("num", 1.0), ("bin", "*", ("num", 2.0), ("num", 3.0)))
    assert parse("2^3^2") == ("bin", "^", ("num", 2.0), ("bin", "^", ("num", 3.0), ("num", 2.0)))
    assert parse("-2^2") == ("neg", ("bin", "^", ("num", 2.0), ("num", 2.0)))
    assert parse("2^-1") == ("bin", "^", ("num", 2.0), ("neg", ("num", 1.0)))
    assert parse("8-2-1") == ("bin", "-", ("bin", "-", ("num", 8.0), ("num", 2.0)), ("num", 1.0))


def test_implicit_multiplication():
    assert parse("2π") == ("bin", "*", ("num", 2.0), ("const", "pi"))
    assert parse("2sin(30)") == ("bin", "*", ("num", 2.0), ("call", "sin", [("num", 30.0)]))
    assert parse("(1+2)(3)")[1] == "*"
    assert parse("2e") == ("bin", "*", ("num", 2.0), ("const", "e"))
    assert parse("3ans") == ("bin", "*", ("num", 3.0), ("ans",))


def test_postfix_and_symbols():
    assert parse("5!") == ("post", "!", ("num", 5.0))
    assert parse("50%") == ("post", "%", ("num", 50.0))
    assert parse("6×2−1÷4") == parse("6*2-1/4")
    assert parse("√(4)") == ("call", "sqrt", [("num", 4.0)])
    assert parse("sqrt(4)") == ("call", "sqrt", [("num", 4.0)])
    assert parse("nCr(5,2)") == ("call", "nCr", [("num", 5.0), ("num", 2.0)])
    assert parse(" .5 + pi ") == ("bin", "+", ("num", 0.5), ("const", "pi"))
    assert parse("mean(1, 2, 3)") == ("call", "mean", [("num", 1.0), ("num", 2.0), ("num", 3.0)])


@pytest.mark.parametrize(
    "bad",
    ["", "   ", "1+", "2 3", "(1", "1)", "foo(2)", "1,2", "sin 30", "..5", "1..2", "sin()",
     "1" * 201, "(" * 60 + "1" + ")" * 60, "2#3", "π2", "①", "2①"],
)
def test_syntax_errors(bad):
    with pytest.raises(CalcError) as e:
        parse(bad)
    assert e.value.code == "syntax"


def test_deep_but_allowed_nesting():
    assert parse("(" * 40 + "1" + ")" * 40) == ("num", 1.0)


def test_long_sign_chains_are_not_nesting():
    assert parse("-" * 60 + "1") == ("num", 1.0)
    assert parse("-" * 61 + "1") == ("neg", ("num", 1.0))
    assert parse("+-+-5") == ("num", 5.0)
    assert parse("2^--3") == ("bin", "^", ("num", 2.0), ("num", 3.0))


def test_superscript_digits_are_exponents():
    assert parse("2²") == ("bin", "^", ("num", 2.0), ("num", 2.0))
    assert parse("10⁻³") == ("bin", "^", ("num", 10.0), ("neg", ("num", 3.0)))
    assert parse("x²".replace("x", "π")) == ("bin", "^", ("const", "pi"), ("num", 2.0))
    assert parse("3²⁵") == ("bin", "^", ("num", 3.0), ("num", 25.0))
