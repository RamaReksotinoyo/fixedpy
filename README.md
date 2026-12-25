# fixedpy

Vectorized exact fixed-point arrays for Python, powered by an **Odin** (`i64` storage + `i128` intermediates) native engine.

## Quickstart (with `uv`)

```bash
# 1. Compile the Odin shared library
make build

# 2. Sync the Python environment with uv
uv sync

# 3. Run Odin + Python parity tests
make test

# 4. Run benchmarks against stdlib Decimal
make bench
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
