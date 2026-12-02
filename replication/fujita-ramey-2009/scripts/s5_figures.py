"""
Stage 5 -- replicate FR (2009) Figures 1 and 2.

Figure 1: cross correlations between labor productivity (prod_t) and the
          separation / job finding rates (s_{t+i}, f_{t+i}), i = -8..8,
          for HP-filtered (lambda = 1600) and first-differenced data.
Figure 2: same with the unemployment rate in place of productivity.

FR's targets (Section 3): peak corr(prod, s) = -0.58 at lag 0; peak
corr(prod, f) = 0.60 with productivity leading by 2-3 quarters; corr(u, s)
above 0.50 at lags 0-4; corr(u, f) strongly negative and contemporaneous.

Output: output/figure1.png, output/figure2.png, output/correlations.csv
"""
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
# spurious BLAS "divide by zero in matmul" warnings on this platform
warnings.filterwarnings("ignore", category=RuntimeWarning)
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
import figstyle as fs  # noqa: E402

HP_LAMBDA = 1600
MAXLAG = 8


def hpfilter(x, lam=HP_LAMBDA):
    """Hodrick-Prescott filter (returns the cyclical component)."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 4:
        return np.full_like(x, np.nan)
    D = np.zeros((n - 2, n))
    for i in range(n - 2):
        D[i, i], D[i, i + 1], D[i, i + 2] = 1.0, -2.0, 1.0
    A = D.T @ D
    trend = np.linalg.solve(np.eye(n) + lam * A, x)
    return x - trend


def cross_correlations(x, y, maxlag=MAXLAG):
    """corr(x_t, y_{t+i}) for i = -maxlag..maxlag (NaN-skipping)."""
    out = {}
    for i in range(-maxlag, maxlag + 1):
        if i >= 0:
            a, b = x[:len(x) - i], y[i:]
        else:
            a, b = x[-i:], y[:len(y) + i]
        m = ~(np.isnan(a) | np.isnan(b))
        out[i] = np.corrcoef(a[m], b[m])[0, 1] if m.sum() > 2 else np.nan
    return out


def panel(ax, cyc_x, cyc_y, title):
    ccs = cross_correlations(cyc_x, cyc_y)
    lags = sorted(ccs)
    vals = [ccs[k] for k in lags]
    ax.plot(lags, vals, "-", color="black", lw=fs.LW_DATA)
    ax.axhline(0, color="black", lw=fs.LW_ZERO_H)
    ax.axvline(0, color="black", lw=fs.LW_ZERO_V)
    # as in the published figures: dotted grid, fixed -1..1 scale
    fs.style_axes(ax, ylim=(-1, 1), ystep=0.2, xstep=2)
    ax.set_title(title, pad=4.5)
    return ccs


def make_figure(cyc, xname, fname, suptitle):
    rows = [("sep", r"s"), ("jf", r"f")]
    xlab = {"prod": r"\mathrm{prod}", "u": r"u"}[xname]
    fig, axes = plt.subplots(2, 2, figsize=(5.9, 5.0))
    all_ccs = {}
    for j, filt in enumerate(["HP", "FD"]):
        for i, (yk, sym) in enumerate(rows):
            ax = axes[i, j]
            title = r"corr$\left(%s_t,\ %s_{t+i}\right)$" % (xlab, sym)
            all_ccs["%s_%s_%s" % (xname, yk, filt)] = panel(
                ax, cyc[filt][xname], cyc[filt][yk], title)
    # column headings make the filter explicit without crowding the panels
    for j, lab in enumerate(["HP filtered", "First differenced"]):
        axes[0, j].annotate(lab, xy=(0.5, 1.24), xycoords="axes fraction",
                            ha="center", va="bottom",
                            fontsize=fs.FS_TITLE)
    fig.tight_layout(h_pad=1.7, w_pad=0.7)
    stem = os.path.join(config.OUTPUT, fname.rsplit(".", 1)[0])
    fs.save(fig, stem)
    print("figure ->", stem + ".{png,pdf,svg}")
    return all_ccs


def main():
    fs.apply()
    agg = pd.read_csv(os.path.join(config.OUTPUT, "aggregates.csv"))
    agg = agg.sort_values("q").reset_index(drop=True)
    sample = agg[(agg["year"] >= 1976) & (agg["year"] <= 2005)]

    series = {
        "prod": sample["prod"].to_numpy(float),
        "u": sample["u"].to_numpy(float),
        "sep": sample["s_haz_sa"].to_numpy(float),
        "jf": sample["f_haz_sa"].to_numpy(float),
    }
    # productivity is a trending level: HP-filter its log and take the
    # growth rate for first differences (standard for labor productivity);
    # the hazard rates and the unemployment rate are HP-filtered / first-
    # differenced in levels.
    cyc = {"HP": {}, "FD": {}}
    for k, v in series.items():
        if k == "prod":
            cyc["HP"][k] = hpfilter(np.log(v))
            cyc["FD"][k] = np.r_[np.nan, np.diff(np.log(v))]
        else:
            cyc["HP"][k] = hpfilter(v)
            cyc["FD"][k] = np.r_[np.nan, np.diff(v)]

    ccs1 = make_figure(cyc, "prod", "figure1.png",
                       "Figure 1: Labor productivity vs. hazard rates")
    ccs2 = make_figure(cyc, "u", "figure2.png",
                       "Figure 2: Unemployment vs. hazard rates")

    rows = []
    for combo, d in {**ccs1, **ccs2}.items():
        for lag, val in d.items():
            rows.append(dict(combo=combo, lag=lag, corr=val))
    pd.DataFrame(rows).to_csv(
        os.path.join(config.OUTPUT, "correlations.csv"), index=False)

    print("\nkey correlations (HP filtered, FR targets in brackets):")
    for name, note in [
            ("prod_sep_HP", "[-0.58 at lag 0]"),
            ("prod_jf_HP", "[0.60, peak at +2..+3]"),
            ("u_sep_HP", "[>0.50 at lags 0..4]"),
            ("u_jf_HP", "[strongly negative, contemporaneous]")]:
        ccs = {**ccs1, **ccs2}[name]
        best = max(ccs.items(), key=lambda kv: abs(kv[1]))
        print("  %-12s peak %+.3f at lag %+d | lag 0: %+.3f  %s" %
              (name, best[1], best[0], ccs[0], note))


if __name__ == "__main__":
    main()
