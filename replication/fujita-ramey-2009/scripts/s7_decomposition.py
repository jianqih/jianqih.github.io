"""
Stage 7 -- replicate FR (2009) Section 4: the decomposition of unemployment
variability into separation-rate and job-finding-rate components.

Static decomposition (Table 1):
  u^ss_t = s_t/(s_t+f_t)
  HP:  d ln u^ss = (1-u_bar_t) d ln s  - (1-u_bar_t) d ln f  + eps     (eq 3)
  FD:  D ln u^ss = (1-u^ss_{t-1}) D ln s - (1-u^ss_{t-1}) D ln f + eps (eq 4)
  betas: beta_x = Cov(du^ss, du^x)/Var(du^ss),  1 = beta_sr+beta_jfr+beta_eps

Dynamic decomposition (Table 2):
  VAR(8) of (du^sr, du^jfr), inverted to MA(inf) (eqs 7-8), then the betas
  of eq (9) + footnote 10.

Output: output/table1.csv, output/table2.csv, output/figure7.png
"""
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from statsmodels.tsa.filters.hp_filter import hpfilter as sm_hp  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
import figstyle as fs  # noqa: E402

# spurious BLAS warnings on this platform
warnings.filterwarnings("ignore", category=RuntimeWarning)

HP_LAMBDA = 1600
VAR_LAGS = 8
MA_HORIZON = 200

# Figure 7 is a high-frequency time series: heavy strokes smear the
# quarter-to-quarter variation, so it uses finer lines than Figures 1-2.
LW_FACTOR = 1.0
LW_REF = 0.8


def hp_trend(x, lam=HP_LAMBDA):
    cyc, trend = sm_hp(x, lamb=lam)
    return np.asarray(trend), np.asarray(cyc)


def static_betas(u_ss, s, f, u_actual, method):
    """Return beta_sr, beta_jfr, beta_eps and the components (d_u, d_sr,
    d_jf, eps) for one filtering method, following FR eqs (3)-(4)."""
    if method == "HP":
        s_tr, _ = hp_trend(s)
        f_tr, _ = hp_trend(f)
        u_ss_tr = s_tr / (s_tr + f_tr)          # u_bar^ss
        u_tr, _ = hp_trend(u_actual)            # u_bar (trend of actual u)
        d_u = np.log(u_ss / u_ss_tr)
        d_sr = (1.0 - u_tr) * np.log(s / s_tr)
        d_jf = -(1.0 - u_tr) * np.log(f / f_tr)
    elif method == "FD":
        d_u = np.log(u_ss[1:] / u_ss[:-1])
        w = 1.0 - u_ss[:-1]
        d_sr = w * np.log(s[1:] / s[:-1])
        d_jf = -w * np.log(f[1:] / f[:-1])
    else:
        raise ValueError(method)
    eps = d_u - d_sr - d_jf

    def beta(x):
        return np.cov(d_u, x, ddof=1)[0, 1] / np.var(d_u, ddof=1)

    return beta(d_sr), beta(d_jf), beta(eps), (d_u, d_sr, d_jf, eps)


def var_ma_coeffs(Y, p, horizon):
    """Fit VAR(p) to (T,2) matrix Y (no constant) and return the MA
    coefficient matrices psi_k (2x2) for k=1..horizon and the innovation
    covariance Sigma (2x2)."""
    T = Y.shape[0]
    X = np.zeros((T - p, 2 * p))
    for lag in range(1, p + 1):
        X[:, 2 * (lag - 1):2 * lag] = Y[p - lag:T - lag, :]
    Z = Y[p:T, :]
    B = np.linalg.lstsq(X, Z, rcond=None)[0]          # (2p, 2)
    E = Z - X @ B
    Sigma = (E.T @ E) / (T - p)

    # companion matrix F (2p x 2p)
    F = np.zeros((2 * p, 2 * p))
    F[:2, :] = B.T
    F[2:, :2 * (p - 1)] = np.eye(2 * (p - 1))
    J = np.zeros((2, 2 * p))
    J[:, :2] = np.eye(2)
    psis = []
    Fk = np.eye(2 * p)
    for _ in range(horizon):
        Fk = Fk @ F
        psis.append(J @ Fk @ J.T)
    return psis, Sigma


def dynamic_betas(d_sr, d_jf, p=VAR_LAGS, horizon=MA_HORIZON):
    """Table 2 betas: VAR(p) -> MA(inf) -> FR eq (9)."""
    Y = np.column_stack([d_sr, d_jf])
    psis, Sigma = var_ma_coeffs(Y, p, horizon)

    v_sr, v_jf = Sigma[0, 0], Sigma[1, 1]
    cov = Sigma[0, 1]

    Phi_sr, Phi_jf = 0.0, 0.0
    for Psi in psis:
        a, b = Psi[0, 0], Psi[0, 1]
        c, d = Psi[1, 0], Psi[1, 1]
        ac, bd = a + c, b + d
        Phi_sr += ac * ac * v_sr + ac * bd * cov
        Phi_jf += bd * bd * v_jf + ac * bd * cov

    # denominator = MA-implied variance of du^ss = du^sr + du^jfr (eq 9),
    # so beta_sr + beta_jfr = 1 exactly.
    var_uss = v_sr + v_jf + 2.0 * cov + Phi_sr + Phi_jf
    beta_sr = (v_sr + cov + Phi_sr) / var_uss
    beta_jf = (v_jf + cov + Phi_jf) / var_uss
    return beta_sr, beta_jf


def main():
    fs.apply()
    q = pd.read_csv(os.path.join(config.WORK, "quarterly.csv")).sort_values("q")
    q["year"] = q["q"].str[:4].astype(int)

    s = q["s_haz_sa"].to_numpy(float)
    f = q["f_haz_sa"].to_numpy(float)
    u_actual = q["urate"].to_numpy(float) / 100.0
    u_ss = s / (s + f)

    table1, table2, fig7data = [], [], {}

    for method in ["HP", "FD"]:
        for sample in ["full", "post85"]:
            if sample == "full":
                sl = slice(None)
            else:
                sl = slice(int(np.argmax(q["year"] >= 1985)), None)
            b_sr, b_jf, b_eps, comps = static_betas(
                u_ss[sl], s[sl], f[sl], u_actual[sl], method)
            d_sr, d_jf = comps[1], comps[2]
            db_sr, db_jf = dynamic_betas(d_sr, d_jf)
            table1.append(dict(method=method, sample=sample,
                               beta_sr=b_sr, beta_jfr=b_jf, beta_eps=b_eps))
            table2.append(dict(method=method, sample=sample,
                               beta_sr=db_sr, beta_jfr=db_jf))
            if sample == "full":
                fig7data[method] = comps

    t1 = pd.DataFrame(table1)
    t2 = pd.DataFrame(table2)
    t1.to_csv(os.path.join(config.OUTPUT, "table1.csv"), index=False)
    t2.to_csv(os.path.join(config.OUTPUT, "table2.csv"), index=False)

    # ---- report ----------------------------------------------------------
    print("Table 1 (static decomposition)  --  FR targets in brackets:")
    print(t1.round(3).to_string(index=False))
    print("   [full HP .405/.587/.008 | full FD .507/.494/-.001]")
    print("   [post85 HP .344/.659/-.003 | post85 FD .457/.543/.000]")
    print("\nTable 2 (dynamic decomposition)  --  FR targets in brackets:")
    print(t2.round(3).to_string(index=False))
    print("   [full HP .669/.331 | full FD .614/.386]")
    print("   [post85 HP .680/.320 | post85 FD .516/.484]")

    # ---- Figure 7 ----------------------------------------------------------
    # layout as in the paper: 2x2, left column HP / right column first
    # differenced, top row separation contribution, bottom row job finding
    # contribution; solid = factor, dashed = du^ss; NBER recessions shaded.
    recessions = [(1980.0, 1980.5), (1981.5, 1982.9), (1990.5, 1991.2),
                  (2001.2, 2001.9)]
    years = q["year"].to_numpy(float) + (q["q"].str[-1].astype(int) - 1) / 4
    fig, axes = plt.subplots(2, 2, figsize=(5.9, 5.0))
    panels = [("sep", 0, 0), ("sep", 0, 1), ("jf", 1, 0), ("jf", 1, 1)]
    for which, row, col in panels:
        method = "HP" if col == 0 else "FD"
        d_u, d_sr, d_jf, _ = fig7data[method]
        n = len(d_u)
        yy = years[:n]
        ax = axes[row, col]
        for x0, x1 in recessions:
            ax.axvspan(x0, x1, color="0.78", zorder=0, lw=0)
        ax.axhline(0, color="black", lw=fs.LW_ZERO_H)
        ax.plot(yy, d_u, color="0.50", lw=LW_REF, ls=(0, (3.0, 1.8)),
                label=r"$du^{ss}_t$", zorder=2)
        if which == "sep":
            contrib, lab = d_sr, r"$du^{sr}_t$"
        else:
            contrib, lab = d_jf, r"$du^{jfr}_t$"
        ax.plot(yy, contrib, color="black", lw=LW_FACTOR,
                label=lab, zorder=3)
        fs.style_axes(ax, ylim=(-0.4, 0.4), ystep=0.1, xstep=0,
                      xlab=None, ydigits=1, xdigits=0)
        ax.set_xticks([1975, 1980, 1985, 1990, 1995, 2000, 2005])
        ax.set_title(lab + " " + (r"(HP filtered)" if method == "HP"
                                  else r"($\Delta$)"), pad=4.0)
    # one shared legend for the whole figure
    handles = [plt.Line2D([], [], color="black", lw=LW_FACTOR),
               plt.Line2D([], [], color="0.50", lw=LW_REF,
                          ls=(0, (3.0, 1.8)))]
    fig.legend(handles, [r"$du^{sr}_t$ or $du^{jfr}_t$", r"$du^{ss}_t$"],
               loc="lower center", ncol=2, frameon=False,
               bbox_to_anchor=(0.5, -0.035), handlelength=2.8,
               columnspacing=2.0)
    fig.tight_layout(h_pad=1.0, w_pad=0.6, rect=(0, 0.05, 1, 1))
    out = os.path.join(config.OUTPUT, "figure7")
    fs.save(fig, out)
    print("\nfigure ->", out + ".{png,pdf,svg}")


if __name__ == "__main__":
    main()
