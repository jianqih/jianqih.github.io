"""
Stage 1 -- extract the handful of CPS basic-monthly fields needed for
matching workers across months, for every month 1976m1-2005m12, reading
the raw fixed-width files straight out of the T7 zips (nothing is
extracted onto the archive).

Output: work/cps_<YYYYMM>.csv.gz  (one row per *person* record, 16+,
valid labor-force recode) plus work/stocks.csv (monthly E/U/I stocks).
"""
import io
import os
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402


def read_lines(ym):
    zpath, member = config.month_zip_and_member(ym)
    # The pre-1994 NBER annual zips carry malformed central-directory extra
    # fields (documented on the T7 archive), which Python's zipfile module
    # rejects; Info-ZIP handles them fine, so stream with `unzip -p`.
    # Never extract onto the archive.
    if ym <= 199312:
        raw = subprocess.run(["unzip", "-p", zpath, member],
                             check=True, capture_output=True).stdout
    else:
        with zipfile.ZipFile(zpath) as zf:
            names = zf.namelist()
            # Census pub zips name the member *.dat or *.cps
            if member not in names:
                member = member.rsplit(".", 1)[0] + ".cps"
            if member not in names:
                raise KeyError("no member for %d in %s" % (ym, zpath))
            raw = zf.read(member)
    # NBER pre-1994 files use \r\n; Census files \n.  splitlines handles both.
    return raw.decode("latin-1").splitlines()


def to_num(series):
    """Blank / dashes / letters -> NaN."""
    s = series.astype(str).str.strip()
    s = s.str.replace(r"[^0-9\-]", "", regex=True)
    return pd.to_numeric(s, errors="coerce")


def sersuf_code(series):
    """CPS serial suffix '-1', 'A'..'Z' -> numeric code, Shimer's mapping."""
    mapping = {chr(65 + i): i + 1 for i in range(26)}
    mapping["Y"], mapping["Z"] = 26, 25          # Shimer's swap
    s = series.astype(str).str.strip().str.upper()
    out = pd.to_numeric(s, errors="coerce")
    out = out.fillna(s.map(mapping)).fillna(0)
    out[s.str.match(r"^-?\s*$")] = 0
    return out.astype("int64")


def extract_month(ym):
    lay = config.layout_for(ym)
    lines = read_lines(ym)
    s = pd.Series(lines)

    def cut(pos):
        a, b = pos
        return s.str.slice(a - 1, b)

    hhkey = cut(lay["hh"][0]).str.strip()
    for sl in lay["hh"][1:]:
        hhkey = hhkey + "|" + cut(sl).str.strip()
    if "gestfips" in lay:
        hhkey = cut(lay["gestfips"]).str.strip() + "|" + hhkey
    if "sersuf" in lay:
        hhkey = hhkey + "|" + cut(lay["sersuf"]).str.strip()

    df = pd.DataFrame({
        "hhkey": hhkey,
        "line": to_num(cut(lay["line"])),
        "mis": to_num(cut(lay["mis"])),
        "age": to_num(cut(lay["age"])),
        "sex": to_num(cut(lay["sex"])),
        "race": to_num(cut(lay["race"])),
        "status": to_num(cut(lay["status"])),
        "fweight": to_num(cut(lay["fweight"])),
    })
    if "rectyp" in lay:          # 1989-93: keep interviewed adults only
        df["rectyp"] = to_num(cut(lay["rectyp"]))
        df = df[df["rectyp"] == 1]
    if "prpertyp" in lay:         # 1994+: 2 = adult civilian household member
        df["prpertyp"] = to_num(cut(lay["prpertyp"]))
        df = df[df["prpertyp"] == 2]

    df = df[(df["age"] >= 16) & df["status"].between(1, 7)]
    df = df[df["fweight"] > 0]
    # put weights in "persons": pre-1994 final weights carry 2 implied
    # decimals, 1994+ final weights 4 implied decimals (verified by
    # comparing weighted totals with published population levels)
    df["fweight"] = df["fweight"] / (100.0 if ym <= 199312 else 10000.0)
    df["ym"] = ym
    return df


def stocks_for_month(df, ym):
    state = df["status"].map(config.STATE_MAPS[config.state_for(ym)])
    w = df["fweight"]
    e = w[state == "E"].sum()
    u = w[state == "U"].sum()
    i = w[state == "I"].sum()
    return dict(ym=int(df["ym"].iloc[0]), e=e, u=u, i=i,
                n_records=len(df))


def main():
    os.makedirs(config.WORK, exist_ok=True)
    stocks_path = os.path.join(config.WORK, "stocks.csv")
    rows = []
    months = config.month_range(config.START_YM, config.END_YM)
    if os.path.exists(stocks_path):
        done = set(pd.read_csv(stocks_path)["ym"])
    else:
        done = set()
    for k, ym in enumerate(months):
        if ym in done:
            continue
        try:
            df = extract_month(ym)
        except Exception as exc:      # noqa: BLE001
            print("%d: FAILED %s" % (ym, exc), flush=True)
            continue
        path = os.path.join(config.WORK, "cps_%d.csv.gz" % ym)
        df.to_csv(path, index=False, compression="gzip")
        row = stocks_for_month(df, ym)
        rows.append(row)
        urate = 100.0 * row["u"] / (row["u"] + row["e"])
        print("%d: n=%6d  u-rate=%5.2f%%" % (ym, row["n_records"], urate),
              flush=True)
        # append incrementally so the run is resumable
        pd.DataFrame([row]).to_csv(stocks_path, mode="a",
                                   header=not os.path.exists(stocks_path),
                                   index=False)
    print("stocks ->", stocks_path)


if __name__ == "__main__":
    main()
