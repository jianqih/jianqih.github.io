"""
Stage 3 -- from matched flows and stocks to the FR hazard rates.

Steps (FR 2009, section 2), in the correct order:
  1. monthly stocks E/U/I from the full CPS cross sections (NSA)
  2. monthly matched gross flows (stage 2, NSA); the redesign-gap months
     are interpolated (log-linear) so the series is complete
  3. margin-error (Abowd-Zellner) correction: rake each month's 3x3
     matched-flow matrix to the measured NSA stocks (rows = stocks at t-1,
     columns = stocks at t) by iterative proportional fitting, i.e.
     reweight the measured flows so implied stocks match reported stocks
  4. monthly transition probabilities  s_hat = EU/e_{t-1},  f_hat = UE/u_{t-1}
  5. time-aggregation correction (FR eq. 2):
        s_hat + f_hat = 1 - exp(-(s+f))
     =>  lambda = -ln(1 - s_hat - f_hat),  s = lambda*s_hat/(s_hat+f_hat),
         f = lambda*f_hat/(s_hat+f_hat)
  6. seasonal adjustment of the hazards (ratio-to-centered-12-MA, month-of-
     year factors normalized on 1998 -- Shimer's match_sa.do); stocks are
     seasonally adjusted separately for the unemployment rate
  7. quarterly averages -> 1976Q1-2005Q4

A MAR (missing-at-random, unadjusted) variant is kept for comparison with
Shimer's published series.

Output: work/monthly.csv, work/quarterly.csv
"""
import glob
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
from config import STATE_MAPS, state_for  # noqa: E402

STATES = ["E", "U", "I"]


def monthly_stocks():
    """NSA monthly stocks from the stage-1 person files."""
    rows = []
    for path in sorted(glob.glob(os.path.join(config.WORK, "cps_*.csv.gz"))):
        ym = int(re.search(r"cps_(\d+)\.csv\.gz", path).group(1))
        df = pd.read_csv(path, usecols=["status", "fweight"])
        df["state"] = df["status"].map(STATE_MAPS[state_for(ym)])
        w = df.groupby("state")["fweight"].sum()
        rows.append(dict(ym=ym, E=w.get("E", 0.0), U=w.get("U", 0.0),
                         I=w.get("I", 0.0)))
    return pd.DataFrame(rows).sort_values("ym").reset_index(drop=True)


def ratio_to_ma_sa(df, cols):
    """Shimer's ratio-to-MA seasonal adjustment, in place per column."""
    out = df.copy()
    for c in cols:
        x = pd.Series(df[c].values, index=pd.DatetimeIndex(
            pd.to_datetime(df["ym"].astype(str), format="%Y%m")))
        # centered 12-term moving average (0.5 weight on the two ends)
        ma = 0.5 * x.shift(6) + x.shift(5) + x.shift(4) + x.shift(3) + \
            x.shift(2) + x.shift(1) + x + x.shift(-1) + x.shift(-2) + \
            x.shift(-3) + x.shift(-4) + x.shift(-5) + 0.5 * x.shift(-6)
        ma = ma / 12.0
        ratio = x / ma
        month = x.index.month
        fac = ratio.groupby(month).mean()
        ref = ratio[x.index.year == 1998].mean()
        out[c + "_sa"] = x.to_numpy() / (fac.loc[month.to_numpy()].to_numpy()
                                         / ref)
    return out


def interp_flows(fl):
    """Log-linear interpolation of the 9 flow cells across gap months."""
    idx = pd.DatetimeIndex(pd.to_datetime(fl["ym"].astype(str),
                                            format="%Y%m"))
    fl = fl.set_index(idx)
    cells = [a + b for a in STATES for b in STATES]
    out = fl.copy()
    for c in cells:
        s = pd.to_numeric(fl[c], errors="coerce")
        s = s.where(s > 0)
        logs = np.log(s)
        logs = logs.interpolate(method="time", limit_direction="both")
        out[c] = np.exp(logs)
    return out.reset_index(drop=True)


def rake(F, row_target, col_target, tol=1e-10, max_iter=500):
    """IPF: biproportionally rescale 3x3 flow matrix F to match margins."""
    F = F.astype(float).copy()
    R = np.asarray(row_target, float)
    C = np.asarray(col_target, float)
    for _ in range(max_iter):
        rs = F.sum(axis=1)
        F *= (R / rs)[:, None]
        cs = F.sum(axis=0)
        F *= (C / cs)[None, :]
        if np.abs(F.sum(axis=1) - R).max() < tol and \
           np.abs(F.sum(axis=0) - C).max() < tol:
            break
    return F


def time_agg(shat, fhat):
    """FR eq. (2): discrete probabilities -> continuous-time hazards."""
    lam = -np.log(1.0 - shat - fhat)
    return lam * shat / (shat + fhat), lam * fhat / (shat + fhat)


def main():
    # ---- NSA stocks and flows --------------------------------------------
    stocks = monthly_stocks()

    fl = pd.read_csv(os.path.join(config.WORK, "flows.csv"))
    fl["ym"] = fl["ym"].astype(int)
    fl = interp_flows(fl)
    fl["ym"] = fl["ym"].astype(int)

    # merge lagged NSA stocks (month t-1) and current NSA stocks (month t)
    stocks_ix = stocks.set_index("ym")
    fl["ym0"] = [ym - 1 if ym % 100 != 1 else ym - 89 for ym in fl["ym"]]
    for s in STATES:
        fl["E0_" + s] = stocks_ix.loc[fl["ym0"], s].values
        fl["E1_" + s] = stocks_ix.loc[fl["ym"], s].values

    # ---- A-Z rake on NSA data, then hazards, then time-agg ---------------
    rows = []
    for _, r in fl.iterrows():
        F = np.array([[r[a + b] for b in STATES] for a in STATES], float)
        row_t = np.array([r["E0_" + s] for s in STATES], float)
        col_t = np.array([r["E1_" + s] for s in STATES], float)
        if (np.any(~np.isfinite(F)) or np.any(F <= 0) or
                np.any(~np.isfinite(row_t)) or np.any(row_t <= 0) or
                np.any(~np.isfinite(col_t)) or np.any(col_t <= 0)):
            rows.append(dict(ym=r["ym"], s_hat=np.nan, f_hat=np.nan,
                             s_hat_mar=np.nan, f_hat_mar=np.nan,
                             s_haz=np.nan, f_haz=np.nan,
                             s_haz_mar=np.nan, f_haz_mar=np.nan))
            continue
        Fr = rake(F, row_t, col_t)
        shat = Fr[0, 1] / row_t[0]          # E -> U
        fhat = Fr[1, 0] / row_t[1]          # U -> E
        s_haz, f_haz = time_agg(shat, fhat)

        # MAR (unadjusted) variant: raw matched flows / raw matched stocks
        shat_mar = r["EU"] / r["m0E"]
        fhat_mar = r["UE"] / r["m0U"]
        if shat_mar + fhat_mar >= 1:
            shat_mar = fhat_mar = np.nan
            s_haz_mar = f_haz_mar = np.nan
        else:
            s_haz_mar, f_haz_mar = time_agg(shat_mar, fhat_mar)

        rows.append(dict(ym=int(r["ym"]), s_hat=shat, f_hat=fhat,
                         s_hat_mar=shat_mar, f_hat_mar=fhat_mar,
                         s_haz=s_haz, f_haz=f_haz,
                         s_haz_mar=s_haz_mar, f_haz_mar=f_haz_mar))

    m = pd.DataFrame(rows)

    # ---- seasonal adjustment ---------------------------------------------
    m = ratio_to_ma_sa(m, ["s_haz", "f_haz", "s_haz_mar", "f_haz_mar",
                           "s_hat", "f_hat"])
    stocks_sa = ratio_to_ma_sa(stocks, ["E", "U", "I"])
    m = m.merge(stocks_sa, on="ym")
    m["urate"] = 100.0 * m["U_sa"] / (m["U_sa"] + m["E_sa"])

    path = os.path.join(config.WORK, "monthly.csv")
    m.to_csv(path, index=False)
    print("monthly ->", path)

    # ---- quarterly -------------------------------------------------------
    m["q"] = (m["ym"] // 100).astype(str) + "Q" + \
        ((m["ym"] % 100 - 1) // 3 + 1).astype(str)
    qcols = ["s_haz_sa", "f_haz_sa", "s_hat_sa", "f_hat_sa",
             "s_haz_mar_sa", "f_haz_mar_sa",
             "E_sa", "U_sa", "I_sa", "urate"]
    q = m.groupby("q")[qcols].mean().reset_index()
    qpath = os.path.join(config.WORK, "quarterly.csv")
    q.to_csv(qpath, index=False)
    print("quarterly ->", qpath)
    print(q.head(3).to_string())
    print(q.tail(3).to_string())


if __name__ == "__main__":
    main()
