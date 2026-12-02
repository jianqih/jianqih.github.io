"""
Stage 2 -- match consecutive CPS months and build weighted gross
worker-flow matrices, following Shimer's match_merge.do / match_flows.do
(the matching FR's series build on).

Matching rules (Shimer):
  * month t-1 keeps MIS 1,2,3,5,6,7 ; month t keeps MIS 2,3,4,6,7,8
  * match on household id, person line, race, sex, and age, where the
    second month's age may equal the first month's age or exceed it by 1
  * any record duplicated on the full key is not matchable
  * flow weight = average of the two months' final weights
  * month pairs across CPS redesigns (Feb 1978, Jul/Oct 1985, Jan 1994,
    Jun-Sep 1995) cannot be matched

Labor-force state mapping by era:
  1976-1988 : E={1,2}  U={3}            I={4,5,6,7}   (Item 19 recode)
  1989-1993 : E={1,2}  U={3,4}          I={5,6,7}     (a_lfsr recode)
  1994-2005 : E={1,2}  U={3,4}=PEMLR    I={5,6,7}

Output: work/flows.csv  -- one row per month pair (second month dated).
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402


from config import STATE_MAPS, state_for  # noqa: E402,F401


def load_month(ym):
    path = os.path.join(config.WORK, "cps_%d.csv.gz" % ym)
    return pd.read_csv(path, dtype={"hhkey": str})


def prepare(df, ym, first_month):
    """Add mis0 (= previous month's MIS) and drop non-matchable rotations."""
    df = df.copy()
    df["mis"] = df["mis"].astype(int)
    if first_month:
        df = df[df["mis"].isin([1, 2, 3, 5, 6, 7])]
        df["mis0"] = df["mis"]
    else:
        df = df[df["mis"].isin([2, 3, 4, 6, 7, 8])]
        df["mis0"] = df["mis"] - 1
    df["state"] = df["status"].map(STATE_MAPS[state_for(ym)])
    df = df.dropna(subset=["state"])
    df = df.drop(columns=["mis", "status"])
    return df


def unique_only(df, keys):
    """Drop records whose key is duplicated (Shimer's dup flags)."""
    dup = df.duplicated(subset=keys, keep=False)
    return df[~dup]


def match_pair(ym0, ym1):
    d0 = prepare(load_month(ym0), ym0, True)
    d1 = prepare(load_month(ym1), ym1, False)

    key = ["hhkey", "line", "race", "sex", "age", "mis0"]
    d0u = unique_only(d0, key).reset_index(drop=True)
    d1u = unique_only(d1, key).reset_index(drop=True)

    # pass 1: exact age match
    m = d0u.merge(d1u, on=key, suffixes=("0", "1"))
    d0_rest = d0u[~d0u[key].apply(tuple, axis=1).isin(
        m[key].apply(tuple, axis=1))]
    d1_rest = d1u[~d1u[key].apply(tuple, axis=1).isin(
        m[key].apply(tuple, axis=1))]

    # pass 2: unmatched on both sides, second month one year older
    d1_rest = d1_rest.assign(age=d1_rest["age"] - 1)
    d1_rest = unique_only(d1_rest, key)
    m2 = d0_rest.merge(d1_rest, on=key, suffixes=("0", "1"))

    out = pd.concat([m, m2], ignore_index=True)

    out["w"] = (out["fweight0"].fillna(0) + out["fweight1"].fillna(0)) / 2.0
    out["pair"] = out["state0"] + out["state1"]
    flows = out.groupby("pair")["w"].sum().to_dict()

    matched0 = out.groupby("state0")["w"].sum().to_dict()
    matched1 = out.groupby("state1")["w"].sum().to_dict()
    return out, flows, matched0, matched1


def main():
    os.makedirs(config.WORK, exist_ok=True)
    pairs = []
    months = config.month_range(config.START_YM, config.END_YM)
    for i in range(len(months) - 1):
        ym0, ym1 = months[i], months[i + 1]
        # wrap Dec -> Jan
        if ym1 % 100 == 1:
            ym1 = (ym0 // 100 + 1) * 100 + 1
        pairs.append((ym0, ym1))

    rows = []
    for ym0, ym1 in pairs:
        if ym1 in config.REDESIGN_SECOND_MONTHS:
            rows.append(dict(ym=ym1, **{k + k2: None for k in "EUI"
                                        for k2 in "EUI"}))
            print("%d: redesign gap (no match)" % ym1, flush=True)
            continue
        try:
            out, flows, m0, m1 = match_pair(ym0, ym1)
        except FileNotFoundError:
            print("%d: input files missing" % ym1, flush=True)
            continue
        row = dict(ym=ym1)
        for a in "EUI":
            for b in "EUI":
                row[a + b] = flows.get(a + b, 0.0)
            row["m0" + a] = m0.get(a, 0.0)
            row["m1" + a] = m1.get(a, 0.0)
        row["n_matched"] = len(out)
        d0, d1 = load_month(ym0), load_month(ym1)
        row["n0"] = len(d0[d0["mis"].isin([1, 2, 3, 5, 6, 7])])
        rows.append(row)
        rate = 100.0 * row["n_matched"] / max(row["n0"], 1)
        print("%d: matched %d (%.1f%%)" % (ym1, row["n_matched"], rate),
              flush=True)

    df = pd.DataFrame(rows)
    path = os.path.join(config.WORK, "flows.csv")
    df.to_csv(path, index=False)
    print("flows ->", path)


if __name__ == "__main__":
    main()
