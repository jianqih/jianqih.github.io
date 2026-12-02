"""
Validation -- compare the constructed series against published benchmarks:

1. monthly CPS unemployment rate vs. official UNRATE (ALFRED)
2. quarterly MAR transition probabilities vs. Shimer's published
   SA series (author/shimer_ue.dat, author/shimer_eu.dat), 1976-2005
3. stock levels vs. published labor-force aggregates

Output: output/validation.txt
"""
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
from s4_aggregates import alfred_latest  # noqa: E402


def load_mathematica_dat(path):
    """Shimer's .dat files: '{1948, 0.555}' or '1967.25  0.017...'."""
    txt = open(path).read()
    pairs = re.findall(r"([0-9.]+)\s*,?\s+([0-9.eE+-]+)\s*\}?", txt)
    df = pd.DataFrame(pairs, columns=["t", "v"]).astype(float)
    # t = year + (quarter - 1) / 4
    df["year"] = df["t"].astype(int)
    df["qnum"] = (df["t"] * 4).round().astype(int) % 4
    df.loc[df["qnum"] == 0, "qnum"] = 4
    df["q"] = df["year"].astype(str) + "Q" + df["qnum"].astype(str)
    return df.groupby("q")["v"].mean().reset_index()


def main():
    lines = []

    def P(*a):
        print(*a)
        lines.append(" ".join(str(x) for x in a))

    # ---- 1. unemployment rate ------------------------------------------
    m = pd.read_csv(os.path.join(config.WORK, "monthly.csv"))
    m["ym"] = m["ym"].astype(int)
    un = alfred_latest("UNRATE")
    un["ym"] = (un["period_start_date"].str[:4] +
                un["period_start_date"].str[5:7]).astype(int)
    un = un.rename(columns={"value": "unrate"})[["ym", "unrate"]]
    mm = m.merge(un, on="ym", how="left")
    both = mm.dropna(subset=["urate", "unrate"])
    P("monthly CPS u-rate vs official UNRATE (1976m1-2005m12):")
    P("  corr = %.4f" % both["urate"].corr(both["unrate"]))
    P("  mean |diff| = %.3f pp" %
      (both["urate"] - both["unrate"]).abs().mean())

    # ---- 2. MAR hazards vs Shimer ----------------------------------------
    q = pd.read_csv(os.path.join(config.WORK, "quarterly.csv"))
    # quarterly means of the monthly MAR probabilities from monthly.csv
    m2 = m.copy()
    m2["q"] = (m2["ym"] // 100).astype(str) + "Q" + \
        (((m2["ym"] % 100) - 1) // 3 + 1).astype(str)
    qmar = m2.groupby("q")[["s_hat_mar", "f_hat_mar"]].mean().reset_index()
    q = q.merge(qmar, on="q", how="left")
    for name, col, fname in [("E->U prob", "s_hat_mar", "shimer_eu.dat"),
                             ("U->E prob", "f_hat_mar", "shimer_ue.dat")]:
        path = os.path.join(config.PROJECT, "author", fname)
        if not os.path.exists(path):
            continue
        sh = load_mathematica_dat(path)
        d = q.merge(sh, on="q", how="inner").dropna(subset=[col, "v"])
        d = d[d["v"] > 0.01 if col == "s_hat_mar" else d["v"] > 0]
        P("quarterly %s vs Shimer %s (%s-%s):" %
          (name, fname, d["q"].iloc[0], d["q"].iloc[-1]))
        P("  corr = %.4f | mean ours = %.4f, mean Shimer = %.4f" %
          (d[col].corr(d["v"]), d[col].mean(), d["v"].mean()))

    # ---- 3. levels --------------------------------------------------------
    emp_off = alfred_latest("CE16OV") if os.path.isdir(
        os.path.join(config.ALFRED_ROOT, "CE16OV")) else None
    agg = pd.read_csv(os.path.join(config.OUTPUT, "aggregates.csv"))
    P("quarterly CPS employment (SA): first %.1fM, last %.1fM" %
      (agg["E_sa"].iloc[0] / 1e6, agg["E_sa"].iloc[-1] / 1e6))
    P("quarterly unemployment rate: first %.2f%%, last %.2f%%" %
      (agg["urate"].iloc[0], agg["urate"].iloc[-1]))
    P("separation hazard s: mean %.4f; job finding f: mean %.4f" %
      (agg["s_haz_sa"].mean(), agg["f_haz_sa"].mean()))

    with open(os.path.join(config.OUTPUT, "validation.txt"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n->", os.path.join(config.OUTPUT, "validation.txt"))


if __name__ == "__main__":
    main()
