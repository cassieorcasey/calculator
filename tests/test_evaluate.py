import pytest

from calculator import CalcError, evaluate


def D(text, **kw):
    return evaluate(text, **kw)["display"]


def code_of(text, **kw):
    with pytest.raises(CalcError) as e:
        evaluate(text, **kw)
    return e.value.code


def test_returns_value_and_display():
    assert evaluate("1+1") == {"value": 2.0, "display": "2"}


def test_degrees_at_special_angles():
    assert D("sin(30)") == "0.5"
    assert D("sin(180)") == "0"
    assert D("cos(90)") == "0"
    assert D("cos(180)") == "-1"
    assert D("tan(45)") == "1"
    assert D("tan(-45)") == "-1"
    assert D("tan(180)") == "0"
    assert D("sin(-90)") == "-1"
    assert D("asin(1)") == "90"
    assert D("atan(1)") == "45"
    assert code_of("tan(90)") == "domain"
    assert code_of("tan(270)") == "domain"


def test_radians():
    assert D("sin(π)", degrees=False) == "0"
    assert D("cos(π)", degrees=False) == "-1"
    assert D("sin(π/2)", degrees=False) == "1"
    assert D("asin(1)", degrees=False) == "1.57079632679"


def test_float_noise_is_hidden():
    assert D("0.1+0.2") == "0.3"
    assert D("-0") == "0"
    assert D("1/3") == "0.333333333333"


def test_precedence():
    assert D("-2^2") == "-4"
    assert D("2^-1") == "0.5"
    assert D("2^3^2") == "512"
    assert D("2π") == "6.28318530718"
    assert D("2sin(30)") == "1"
    assert D("(1+2)(3+4)") == "21"
    assert D("8-2-1") == "5"
    assert D("12/3/2") == "2"


def test_functions():
    assert D("√(16)") == "4"
    assert D("root(3,-8)") == "-2"
    assert D("root(4,16)") == "2"
    assert D("ln(e)") == "1"
    assert D("log(1000)") == "3"
    assert D("exp(0)") == "1"
    assert D("abs(-3)") == "3"
    assert D("round(2.5)") == "3"
    assert D("round(-2.5)") == "-3"
    assert D("round(3.14159,2)") == "3.14"
    assert D("mean(1,2,3)") == "2"
    assert D("stdev(2,4,4,4,5,5,7,9)") == "2.1380899353"
    assert D("stdevp(2,4,4,4,5,5,7,9)") == "2"
    assert D("nCr(5,2)") == "10"
    assert D("nPr(5,2)") == "20"
    assert D("0!") == "1"
    assert D("5!") == "120"
    assert D("50%") == "0.5"
    assert D("0^0") == "1"


def test_ans():
    assert D("ans*2", ans=21) == "42"
    assert D("ans", ans=-0.5) == "-0.5"
    assert code_of("ans+1") == "no_ans"


def test_scientific_display():
    assert D("10^20") == "1e20"
    assert D("10^-7") == "1e-7"
    assert D("1.5×10^-12") == "1.5e-12"
    assert D("2^0.5") == "1.41421356237"


@pytest.mark.parametrize(
    "text,code",
    [
        ("1/0", "domain"),
        ("0^-1", "domain"),
        ("√(-1)", "domain"),
        ("ln(0)", "domain"),
        ("log(-1)", "domain"),
        ("asin(2)", "domain"),
        ("2.5!", "domain"),
        ("(-1)!", "domain"),
        ("stdev(1)", "domain"),
        ("root(2,-4)", "domain"),
        ("root(0,4)", "domain"),
        ("root(1.5,4)", "domain"),
        ("nCr(2,5)", "domain"),
        ("nCr(5.5,2)", "domain"),
        ("round(1,0.5)", "domain"),
        ("171!", "too_big"),
        ("9^9^9", "too_big"),
        ("exp(1000)", "too_big"),
        ("nCr(1001,2)", "too_big"),
        ("nPr(1000,1000)", "too_big"),
        ("sin(1,2)", "syntax"),
        ("root(4)", "syntax"),
        ("round(1,2,3)", "syntax"),
        ("1+", "syntax"),
    ],
)
def test_errors(text, code):
    assert code_of(text) == code


def test_huge_inputs_fail_fast():
    assert code_of("9" * 199 + "!") == "too_big"
    assert code_of("(" * 60 + "1" + ")" * 60) == "syntax"


# ---- final review findings ----

def test_tiny_negative_degree_angles_do_not_crash():
    assert D("sin(-10^-15)") == "0"
    assert D("cos(-10^-20)") == "1"
    assert D("tan(-10^-15)") == "0"
    assert D("sin(ans)", ans=-2.77555756156e-17) == "0"


def test_round_large_numbers():
    assert D("round(10^28)") == "1e28"
    assert D("round(10^20,15)") == "1e20"
    assert D("round(1.5×10^300,15)") == "1.5e300"
    assert D("round(10^14,15)") == "1e14"


def test_radian_noise_scales_with_the_angle():
    assert D("sin(10π)", degrees=False) == "0"
    assert D("sin(100π)", degrees=False) == "0"
    assert D("sin(10^-10)", degrees=False) == "1e-10"


def test_adjacent_names_multiply():
    assert D("esin(30)") == D("e×sin(30)")
    assert D("ee") == D("e×e")
    assert D("eans", ans=2) == D("e×2")
    assert D("anse", ans=2) == D("2×e")
    assert D("eln(e)") == D("e")
    assert D("pie") == D("π×e")
    assert D("exp(1)") == D("e")


def test_unusual_digits():
    assert D("2²") == "4"
    assert D("2²+1") == "5"
    assert D("10⁻²") == "0.01"
    assert D("٣+٤") == "7"  # Arabic-Indic digits still read as numbers
    assert code_of("①+1") == "syntax"


def test_odd_roots_of_negative_numbers_are_real():
    assert D("(-8)^(1/3)") == "-2"
    assert D("(-8)^(2/3)") == "4"
    assert D("(-32)^0.2") == "-2"
    assert D("(-8)^(-1/3)") == "-0.5"
    assert code_of("(-8)^(1/2)") == "domain"
    assert code_of("(-1)^0.3") == "domain"
    assert code_of("(-2)^π") == "domain"
