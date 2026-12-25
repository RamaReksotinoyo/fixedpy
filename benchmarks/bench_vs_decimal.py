"""Fair benchmark suite: fixedpy (Odin) vs Python stdlib Decimal.

Rules followed:
  1. Speed runs have tracemalloc OFF, 1 warm-up, median of `runs` iterations.
  2. Memory runs execute in isolated subprocesses for true OS peak RSS.
  3. Every benchmark asserts 100% exact equality against Python Decimal first.
"""

from array import array
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
import ctypes
import itertools
import json
import platform
import random
import statistics
import subprocess
import sys
import time

if platform.system() != "Windows":
    import resource

from fixedpy import FixedArray, Rounding

Q4 = Decimal("0.0001")
FEE_RATE = Decimal("0.025")
TAX_RATE = Decimal("0.11")


def make_data(n: int, num_groups: int = 1_000, seed: int = 42):
    rng = random.Random(seed)
    strs = [
        f"{'-' if rng.random() < 0.05 else ''}{rng.randint(1, 50_000)}.{rng.randint(0, 9999):04d}"
        for _ in range(n)
    ]
    gids = array("I", (rng.randrange(num_groups) for _ in range(n)))
    return strs, gids


def median_ms(fn, runs: int = 5) -> float:
    fn()  # warm-up
    samples: list[float] = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return statistics.median(samples)


def run_speed_suite(n: int, num_groups: int = 1_000, runs: int = 5) -> None:
    strs, gids = make_data(n, num_groups)
    decs = [Decimal(s) for s in strs]
    arr = FixedArray.from_strings(strs, scale=4)

    # --- 1. Parse from strings ---
    assert FixedArray.from_strings(strs, scale=4).to_decimals() == decs
    t_parse_dec = median_ms(lambda: [Decimal(s) for s in strs], runs)
    t_parse_fp = median_ms(lambda: FixedArray.from_strings(strs, scale=4), runs)

    # --- 2. Arithmetic + Rounding (amount * 0.025, ROUND_HALF_UP) ---
    assert arr.mul(FEE_RATE, rounding=Rounding.HALF_UP).to_decimals() == [
        (d * FEE_RATE).quantize(Q4, rounding=ROUND_HALF_UP) for d in decs
    ]
    t_mul_dec = median_ms(
        lambda: [(d * FEE_RATE).quantize(Q4, rounding=ROUND_HALF_UP) for d in decs],
        runs,
    )
    t_mul_fp = median_ms(lambda: arr.mul(FEE_RATE, rounding=Rounding.HALF_UP), runs)

    # --- 3. Aggregations (sum + cumsum) ---
    assert arr.sum() == sum(decs)
    assert arr.cumsum().to_decimals() == list(itertools.accumulate(decs))
    t_agg_dec = median_ms(lambda: (sum(decs), list(itertools.accumulate(decs))), runs)
    t_agg_fp = median_ms(lambda: (arr.sum(), arr.cumsum()), runs)

    # --- 4. Group-By Sum ---
    def py_group_sum():
        totals = [Decimal(0)] * num_groups
        for val, gid in zip(decs, gids):
            totals[gid] += val
        return totals

    assert arr.group_sum(gids, num_groups).sums.to_decimals() == py_group_sum()
    t_grp_dec = median_ms(py_group_sum, runs)
    t_grp_fp = median_ms(lambda: arr.group_sum(gids, num_groups), runs)

    # --- 5. End-to-End Settlement Pipeline (strings -> parse -> fee & tax -> group_sum) ---
    def py_e2e():
        totals = [Decimal(0)] * num_groups
        for s, gid in zip(strs, gids):
            amt = Decimal(s)
            fee = (amt * FEE_RATE).quantize(Q4, rounding=ROUND_HALF_UP)
            tax = (fee * TAX_RATE).quantize(Q4, rounding=ROUND_HALF_UP)
            totals[gid] += amt - fee - tax
        return totals

    def fp_e2e():
        a = FixedArray.from_strings(strs, scale=4)
        fee = a.mul(FEE_RATE, rounding=Rounding.HALF_UP)
        tax = fee.mul(TAX_RATE, rounding=Rounding.HALF_UP)
        net = a - fee - tax
        return net.group_sum(gids, num_groups).sums

    assert fp_e2e().to_decimals() == py_e2e()
    t_e2e_dec = median_ms(py_e2e, runs)
    t_e2e_fp = median_ms(fp_e2e, runs)

    rows = [
        ("Parse strings", t_parse_dec, t_parse_fp),
        ("Mul + ROUND_HALF_UP", t_mul_dec, t_mul_fp),
        ("Sum + Cumsum", t_agg_dec, t_agg_fp),
        ("Group-by sum", t_grp_dec, t_grp_fp),
        ("End-to-end pipeline", t_e2e_dec, t_e2e_fp),
    ]

    print(f"\n=== Speed Benchmark (N = {n:,}, {num_groups:,} groups, median of {runs} runs) ===")
    print(f"{'Workload':<24} | {'Decimal (ms)':>12} | {'fixedpy (ms)':>12} | {'Speedup':>9}")
    print("-" * 66)
    for name, td, tf in rows:
        print(f"{name:<24} | {td:12.2f} | {tf:12.2f} | {td / tf:8.1f}x")


def _rss_mb() -> float:
    system = platform.system()
    if system == "Windows":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_uint32),
                ("PageFaultCount", ctypes.c_uint32),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
        ctypes.windll.psapi.GetProcessMemoryInfo(  # type: ignore[attr-defined]
            handle, ctypes.byref(counters), counters.cb
        )
        return counters.PeakWorkingSetSize / (1024 * 1024)

    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes; Linux reports kilobytes.
    return raw / (1024 * 1024) if system == "Darwin" else raw / 1024


def _memory_worker(engine: str, n: int) -> None:
    strs, gids = make_data(n, 1_000)
    if engine == "decimal":
        decs = [Decimal(s) for s in strs]
        fees = [(d * FEE_RATE).quantize(Q4, rounding=ROUND_HALF_UP) for d in decs]
        taxes = [(f * TAX_RATE).quantize(Q4, rounding=ROUND_HALF_UP) for f in fees]
        nets = [a - f - t for a, f, t in zip(decs, fees, taxes)]
        _ = sum(nets)
    else:
        a = FixedArray.from_strings(strs, scale=4)
        fees = a.mul(FEE_RATE, rounding=Rounding.HALF_UP)
        taxes = fees.mul(TAX_RATE, rounding=Rounding.HALF_UP)
        nets = a - fees - taxes
        _ = nets.sum()

    print(json.dumps({"engine": engine, "peak_rss_mb": round(_rss_mb(), 1)}))


def run_memory_suite(n: int) -> None:
    print(f"\n=== Peak OS RSS Memory (N = {n:,}, isolated subprocesses) ===")
    results = {}
    for engine in ("decimal", "fixedpy"):
        proc = subprocess.run(
            [sys.executable, __file__, "--mem-worker", engine, str(n)],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(proc.stdout.strip())
        results[engine] = data["peak_rss_mb"]

    print(f"Python Decimal peak RSS: {results['decimal']:7.1f} MB")
    print(f"fixedpy (Odin) peak RSS: {results['fixedpy']:7.1f} MB")
    print(f"Memory ratio:            {results['decimal'] / results['fixedpy']:6.1f}x less RSS")


def main() -> None:
    if len(sys.argv) >= 4 and sys.argv[1] == "--mem-worker":
        _memory_worker(sys.argv[2], int(sys.argv[3]))
        return

    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    run_speed_suite(n)
    run_memory_suite(n)


if __name__ == "__main__":
    main()
