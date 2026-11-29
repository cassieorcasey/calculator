# calculator

A scientific calculator written in Python, with its own tokenizer and recursive-descent parser. It never calls `eval`, `exec` or `ast`, and it uses only the standard library.

It powers the **Calculator** tool on the [cassandra.suite Tools desktop](https://cassieorcasey.github.io/cassandra-home/tools/), which runs these exact files in the browser through [Pyodide](https://pyodide.org). There is no JavaScript rewrite and no server.

## Example

```python
>>> from calculator import evaluate
>>> evaluate("2π")
{'value': 6.283185307179586, 'display': '6.28318530718'}
>>> evaluate("2sin(30)")["display"]
'1'
>>> evaluate("sin(π)", degrees=False)["display"]
'0'
>>> evaluate("ans × 4", ans=1.5)["display"]
'6'
>>> evaluate("1/0")
Traceback (most recent call last):
  ...
calculator.parser.CalcError: domain
```

`evaluate(text, *, degrees=True, ans=None)` returns the result as a float and as a display string with at most 12 significant digits, so `0.1+0.2` shows `0.3`, `10^20` shows `1e20` and `10^-7` shows `1e-7`.

## Grammar

From the weakest binding to the strongest:

| Level | Operators | Example |
|---|---|---|
| 1 | `+` `-` | `8-2-1` = 5 |
| 2 | `*` `/` and implicit multiplication | `2π`, `3(4+1)`, `2sin(30)` |
| 3 | unary minus | `-2^2` = −4 |
| 4 | `^`, right-associative | `2^3^2` = 512, `2^-1` = 0.5 |
| 5 | postfix `!` and `%` | `5!` = 120, `50%` = 0.5 |
| 6 | numbers, `π`/`pi`, `e`, `ans`, brackets, function calls | |

The keypad symbols `×`, `÷`, `−` and `√` mean the same as `*`, `/`, `-` and `sqrt`. Implicit multiplication applies before a bracket, a name or a constant, never before a number, so `2 3` and `π2` are syntax errors. Letters that run together are split into known names, so `esin(30)` means e × sin(30) while `exp(1)` stays one function. Scientific notation such as `1e3` is not accepted: `2e` means 2 × e. Superscript digits are exponents, so a pasted `2²` is 2^2 and `10⁻³` is 10^-3. A run of signs is collapsed, so `--5` is 5.

## Functions

| Group | Functions |
|---|---|
| Trigonometry (degrees by default) | `sin` `cos` `tan` `asin` `acos` `atan` |
| Roots, powers, logs | `sqrt(x)` or `√(x)`, `root(n, x)`, `exp(x)`, `ln(x)`, `log(x)` (base 10) |
| General | `abs(x)`, `round(x)`, `round(x, n)` (halves round away from zero) |
| Statistics | `mean(…)`, `stdev(…)` (sample), `stdevp(…)` (population) |
| Combinatorics | `nPr(n, r)`, `nCr(n, r)`, `n!` |

A negative number raised to a fraction p/q with an odd q has a real result, as in Desmos: `(-8)^(1/3)` is −2 and `(-8)^(2/3)` is 4. With an even q it is an error.

In degrees, multiples of 90° give exact results: `sin(180)` is 0 and `tan(90)` is an error rather than a huge number.

## Errors

A calculation that cannot be done raises `CalcError`, whose `code` is one of:

| Code | Meaning | Examples |
|---|---|---|
| `syntax` | incomplete or malformed input, unknown name, wrong number of arguments, more than 200 characters, more than 50 nested levels | `1+`, `foo(2)`, `sin(1,2)` |
| `domain` | undefined for this input | `1/0`, `√(-1)`, `ln(0)`, `tan(90)`, `2.5!`, `(-8)^(1/2)` |
| `too_big` | the result does not fit in a float, or the input is past a limit | `171!`, `9^9^9`, `nCr(1001, 2)` |
| `no_ans` | `ans` used before any answer exists | `ans+1` |

## Run the tests

Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

On every push to `main`, GitHub Actions runs the tests and publishes `calculator/*.py` to GitHub Pages under `/py/calculator/`, where the Tools desktop loads them.
