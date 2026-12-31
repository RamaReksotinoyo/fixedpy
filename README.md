# fixedpy

[![PyPI](https://img.shields.io/pypi/v/fixedpy.svg)](https://pypi.org/project/fixedpy/)
[![CI](https://github.com/RamaReksotinoyo/fixedpy/actions/workflows/ci.yml/badge.svg)](https://github.com/RamaReksotinoyo/fixedpy/actions/workflows/ci.yml)

> Early release (`v0.1.0`) — API may evolve before `1.0`.

Does Python consume more memory and run slower on heavy numeric loops? **Yes.**
So what if we tackle one of the biggest culprits in financial/backend Python—**`decimal.Decimal`**—and move the heavy lifting into **Odin**?

## Why `fixedpy` exists

When working with money (payments, ledgers, settlements), Python's `float` isn't safe due to binary rounding errors—so you reach for `decimal.Decimal`.

The problem is what `Decimal` costs at scale:
* **Memory bloat:** Each Python `Decimal` is a heap-allocated `PyObject` (~112 bytes including its list pointer).
* **Allocation churn:** `Decimal` is immutable, so every `+`, `*`, or `.quantize()` allocates a brand-new object on the heap.
* **Slow loops:** Iterating over hundreds of thousands of rows pays Python interpreter and pointer-chasing overhead on every single item.

**`fixedpy`** applies the **NumPy model** to exact money math:
* Stores values in contiguous **64-bit integer (`i64`)** arrays (8 bytes per number) with an explicit decimal scale (`0..18`).
* Runs arithmetic, rounding (`HALF_UP`, `HALF_EVEN`, `DOWN`, `FLOOR`, `CEIL`), aggregations, group-by, and string parsing in **Odin** using **128-bit (`i128`) intermediates** with **zero per-item heap allocations inside the engine**.
* Zero external Python runtime dependencies—just a tiny native shared library called via `ctypes`.

## Safety & Semantics

* **Overflow protection:** Every operation checks `i64` bounds (and `i128` intermediates) and raises `OverflowError` instead of silently wrapping. `.sum()` accumulates in `i128` and returns an exact Python `Decimal`.
* **No silent floats:** Passing a `float` or `bool` scalar raises `TypeError`—use `int`, `str`, or `Decimal`.
* **Exact `add` / `sub`:** Adding or subtracting arrays or scalars with different scales automatically widens to `max(scale_a, scale_b)` with zero silent rounding.
* **Explicit `mul` / `div` rounding:** `mul` and `div` keep the left array's scale and round `Rounding.HALF_UP` by default (pass `out_scale=` and `rounding=` to override).

## Value Limits (`i64` storage)

Because every element is stored as a signed 64-bit integer (`±9,223,372,036,854,775,807`), **higher scale means a smaller maximum value**:

| Scale | Decimal places | Approximate max value (`±`) | Good for |
|---:|---:|---|---|
| `2` | `0.01` | ~92 quadrillion (`9.22 × 10^16`) | Cents / fiat totals |
| `4` | `0.0001` | ~922 trillion (`9.22 × 10^14`) | Standard fintech / fees / tax |
| `8` | `0.00000001` | ~92 billion (`9.22 × 10^10`) | FX rates / satoshis |
| `18` | `10^-18` | ~9.22 | High-precision fractional ratios only |

## Benchmark (`fixedpy` vs stdlib `Decimal`)

Measured on **Apple M1** (`macOS 26.3.1`, **Python 3.15.2**, **Odin `dev-2026-05`**) with **1,000,000 rows** across **1,000 groups** (median of 5 runs, `tracemalloc` off, 100% exact parity verified against `Decimal` before timing):

| Workload | `Decimal` (ms) | `fixedpy` (ms) | Speedup |
|---|---:|---:|---:|
| Parse strings | 281.21 | **34.89** | **8.1×** |
| Mul + `ROUND_HALF_UP` | 319.72 | **13.73** | **23.3×** |
| Sum + Cumsum | 145.37 | **1.49** | **97.3×** |
| Group-by sum | 90.26 | **1.16** | **78.0×** |
| End-to-end settlement pipeline | 619.16 | **65.72** | **9.4×** |

**Peak OS RSS** (isolated subprocesses, `N = 1,000,000`):
* Python `Decimal`: **613.0 MB**
* `fixedpy` (Odin): **148.7 MB** (**4.1× less total process RAM**)

*(Both RSS totals include the Python interpreter and the 1,000,000 raw input strings, so the memory reduction on the numeric arrays themselves is even larger than 4.1×.)*

## Installation

Prebuilt wheels are available on [PyPI](https://pypi.org/project/fixedpy/) for **macOS (arm64)**, **Linux (x86_64 & arm64)**, and **Windows (x64)** — **no Odin compiler required**:

```bash
uv add fixedpy
# or
pip install fixedpy
```

## Usage

```python
from fixedpy import FixedArray, Rounding

amounts = FixedArray.from_strings(["100.00", "250.50", "-50.00"], scale=4)
fees    = amounts.mul("0.025", rounding=Rounding.HALF_UP)
net     = amounts - fees

print(net.sum())                         # Decimal('292.9875')
print(net.cumsum().to_decimals())        # Running balances
print(net.group_sum([0, 1, 0], 2).sums)  # Per-group rollups
```

*(Note: calling `.to_decimals()` materializes one Python `Decimal` per element—keep your math inside `FixedArray` and only convert final results or summaries.)*

## License

MIT — see [LICENSE](LICENSE).
