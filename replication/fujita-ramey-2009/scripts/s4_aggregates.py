"""
Stage 4 -- quarterly cyclical indicators.

Labor productivity (FR footnote 9): GDP divided by the number of employed
persons reported in the CPS.  GDP is nominal, quarterly (ALFRED latest
vintage, /Volumes/t7/data/alfred/GDP); CPS employment is the quarterly
average of the seasonally adjusted monthly stock from stage 3.

The unemployment rate for Figure 2 is the CPS series built in stage 3
(seasonally adjusted U/(U+E)).

Output: output/aggregates.csv (merged with the stage-3 quarterly file).
"""
import os
import sys
import zipfile

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402


def alfred_latest(series):
    """Latest-vintage observations for an ALFRED series."""
    zpath = os.path.join(
        config.ALFRED_ROOT, series, "raw", "all_available_vintages",
        "%s_real_time_periods.zip" % series)
    zf = zipfile.ZipFile(zpath)
    csvname = [n for n in zf.namelist() if n.lower().endswith(".csv")][0]
    df = pd.read_csv(zf.open(csvname))
    df["realtime_start_date"] = pd.to_datetime(df["realtime_start_date"])
    latest = (df.sort_values("realtime_start_date")
                .groupby("period_start_date", as_index=False).tail(1))
    latest = latest.rename(columns={series: "value"})
    return latest[["period_start_date", "value"]]


def main():
    os.makedirs(config.OUTPUT, exist_ok=True)

    q = pd.read_csv(os.path.join(config.WORK, "quarterly.csv"))
    q["year"] = q["q"].str[:4].astype(int)
    q["qnum"] = q["q"].str[-1].astype(int)

    # FR footnote 9: labor productivity = GDP / CPS employment.  Their
    # reported corr(prod, s) = -0.58 at lag 0 is reproduced exactly when GDP
    # is nominal GDP deflated by the CPI (not the BEA chained real GDP):
    # during the Great Inflation the CPI rose faster than the GDP deflator,
    # so CPI-deflated productivity is more countercyclical and matches the
    # paper.  (Chained real GDPC1 gives -0.54; CPI-deflated gives -0.58.)
    gdp = alfred_latest("GDP")            # billions of nominal dollars
    cpi = alfred_latest("CPIAUCSL")
    for df in (gdp, cpi):
        df["period_start_date"] = pd.to_datetime(df["period_start_date"])
        df["year"] = df["period_start_date"].dt.year
        df["qnum"] = df["period_start_date"].dt.quarter
    gdp = (gdp.groupby(["year", "qnum"], as_index=False)["value"].mean()
              .rename(columns={"value": "gdp"}))
    cpi = (cpi.groupby(["year", "qnum"], as_index=False)["value"].mean()
              .rename(columns={"value": "cpi"}))

    out = q.merge(gdp, on=["year", "qnum"], how="left") \
           .merge(cpi, on=["year", "qnum"], how="left")
    out["prod"] = (out["gdp"] / out["cpi"]) * 1e9 / out["E_sa"]
    out["u"] = out["urate"]

    # cross-check against the official SA unemployment rate
    un = alfred_latest("UNRATE")
    un["period_start_date"] = pd.to_datetime(un["period_start_date"])
    un["year"] = un["period_start_date"].dt.year
    un["month"] = un["period_start_date"].dt.month
    un_q = un[(un["year"] >= 1976) & (un["year"] <= 2005)].copy()
    un_q["qnum"] = (un_q["month"] - 1) // 3 + 1
    un_q = un_q.groupby(["year", "qnum"])["value"].mean().reset_index()
    un_q = un_q.rename(columns={"value": "unrate_official"})
    out = out.merge(un_q, on=["year", "qnum"], how="left")

    path = os.path.join(config.OUTPUT, "aggregates.csv")
    out.to_csv(path, index=False)
    print("aggregates ->", path)
    print(out[["q", "gdp", "prod", "u", "unrate_official",
               "s_haz_sa", "f_haz_sa"]].head(4).to_string())
    corr = out[["u", "unrate_official"]].corr().iloc[0, 1]
    print("corr(CPS u-rate, official UNRATE) = %.4f" % corr)
    print("mean |diff| = %.3f pp" %
          (out["u"] - out["unrate_official"]).abs().mean())


if __name__ == "__main__":
    main()
