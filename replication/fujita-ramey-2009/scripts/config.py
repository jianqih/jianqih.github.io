"""
Fujita-Ramey (2009, AEJ:Macro) "The Cyclicality of Separation and Job
Finding Rates" -- replication of Figures 1 and 2.

Paths and data locations.  Edit T7_ROOT / PROJECT here or set the
FR2009_T7 / FR2009_WORK environment variables.
"""
import os

# --- locations -------------------------------------------------------------
T7_ROOT = os.environ.get("FR2009_T7", "/Volumes/t7")
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.environ.get("FR2009_WORK", os.path.join(PROJECT, "work"))
OUTPUT = os.path.join(PROJECT, "output")

CPS_RAW = os.path.join(T7_ROOT, "data", "cps", "basic_monthly", "raw")
ALFRED_ROOT = os.path.join(T7_ROOT, "data", "alfred")

# --- sample ----------------------------------------------------------------
START_YM = 197601          # first CPS basic monthly file on the NBER archive
END_YM = 200512            # FR sample: 1976Q1-2005Q4

# Month pairs with no usable match (CPS sample redesigns), following
# Shimer's match_flows.do: the *second* month of the pair is listed.
REDESIGN_SECOND_MONTHS = {197601, 197801, 198507, 198510, 199401,
                          199506, 199507, 199508, 199509}

# --- CPS fixed-width layouts -------------------------------------------------
# All positions are 1-indexed, inclusive, exactly as in Shimer's
# match_extract.do (author/shimer_gwf/match_extract.do), cross-checked
# against the layout files in /Volumes/t7/data/cps/basic_monthly/docs/.
#
# Fields: mis, hh (list of raw slices), line, age, sex, race, status,
#         fweight  [+ rectyp for 1989-93, gestfips/hrhhid for 1994-95:05]

LAYOUT_1976 = dict(
    era="1976-77", mis=(2, 2), hh=[(4, 8), (9, 12), (25, 26)],
    line=(94, 95), age=(97, 98), race=(100, 100), sex=(101, 101),
    status=(109, 109), fweight=(121, 132),
)
LAYOUT_1978 = dict(                      # Jan 1978 - Dec 1983
    era="1978-83", mis=(2, 2), hh=[(4, 15)],
    line=(94, 95), age=(97, 98), race=(100, 100), sex=(101, 101),
    status=(109, 109), fweight=(121, 132),
)
LAYOUT_1984 = dict(                      # Jan 1984 - Dec 1988
    era="1984-88", mis=(2, 2), hh=[(4, 15)],
    line=(541, 542), age=(97, 98), race=(100, 100), sex=(101, 101),
    status=(109, 109), fweight=(121, 132),
)
LAYOUT_1989 = dict(                      # Jan 1989 - Dec 1993
    era="1989-93", mis=(70, 70), hh=[(145, 156)],
    line=(264, 265), age=(270, 271), race=(280, 280), sex=(275, 275),
    status=(348, 348), fweight=(398, 405), rectyp=(144, 144),
)
LAYOUT_1994 = dict(                      # Jan 1994 - May 1995
    era="1994-95:05", mis=(63, 64), hh=[(1, 12)], gestfips=(93, 94),
    sersuf=(75, 76), line=(147, 148), age=(122, 123), sex=(129, 130),
    race=(139, 140), prpertyp=(161, 162), status=(180, 181),
    fweight=(613, 622),
)
LAYOUT_1995 = dict(                      # Jun 1995 - Dec 2005
    # note: HRSERSUF is deliberately NOT part of the matching key here --
    # its coding changed with the May 2004 geography changeover
    # ('-1' -> '1', letters -> numbers), which would break the Apr->May
    # 2004 match.  HRHHID (1-15) alone is unique within month.
    era="1995:06-2005", mis=(63, 64), hh=[(1, 15)],
    line=(147, 148), age=(122, 123), sex=(129, 130),
    race=(139, 140), prpertyp=(161, 162), status=(180, 181),
    fweight=(613, 622),
)

# --- labor-force state maps (per era) ---------------------------------------
# status codes: 1976-88 "Item 19" recode; 1989-93 a_lfsr; 1994+ PEMLR.
STATE_MAPS = {
    "U1": {1: "E", 2: "E", 3: "U", 4: "I", 5: "I", 6: "I", 7: "I"},
    "U34": {1: "E", 2: "E", 3: "U", 4: "U", 5: "I", 6: "I", 7: "I"},
}


def state_for(ym):
    return "U1" if ym <= 198812 else "U34"


def layout_for(ym):
    if ym <= 197712:
        return LAYOUT_1976
    if ym <= 198312:
        return LAYOUT_1978
    if ym <= 198812:
        return LAYOUT_1984
    if ym <= 199312:
        return LAYOUT_1989
    if ym <= 199505:
        return LAYOUT_1994
    return LAYOUT_1995


# --- labor-force status recoding ---------------------------------------------
# CPS "monthly labor force recode" (MLR / PEMLR):
#   1 employed-at work, 2 employed-absent, 3 unemployed, 4 unemployed
#   (pre-1994: 3 looking / 4 on layoff), 5-7 not in labor force.
# We use E={1,2}, U={3,4}, I={5,6,7} consistently for flows and stocks
# (Shimer's match_flows.do recodes status 4 as I before 1990 and as U
# afterwards; we keep the modern definition in both -- the affected group
# is tiny and the choice is documented in the README).

def month_zip_and_member(ym):
    """Return (zip path, member name) for a YYYYMM."""
    y, m = divmod(ym, 100)
    if y <= 1993:
        zpath = os.path.join(CPS_RAW, str(y), "cpsb%02d.zip" % (y % 100))
        member = "cpsb%02d%02d" % (y % 100, m)
    else:
        mon = ["jan", "feb", "mar", "apr", "may", "jun",
               "jul", "aug", "sep", "oct", "nov", "dec"][m - 1]
        zpath = os.path.join(CPS_RAW, str(y),
                             "%s%02dpub.zip" % (mon, y % 100))
        member = "%s%02dpub.dat" % (mon, y % 100)
    return zpath, member


def month_range(start_ym, end_ym):
    out, ym = [], start_ym
    while ym <= end_ym:
        out.append(ym)
        ym += 1
        if ym % 100 == 13:
            ym += 88
    return out
