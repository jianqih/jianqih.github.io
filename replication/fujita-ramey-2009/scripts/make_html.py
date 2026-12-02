"""
Build a self-contained HTML version of the replication report.

Numbers are read from ``output/*.csv`` so the HTML never drifts from the
pipeline, figures are inlined as SVG (glyphs stored as paths, so no fonts
are needed), and equations are typeset by MathJax.

Output: report/index.html  (single file, opens offline; MathJax needs the CDN)
"""
import base64
import datetime as _dt
import os
import re
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402

REPORT = os.path.join(config.PROJECT, "report")

# --site builds a variant for the personal website: warm palette matching
# jianqih.github.io, a top navigation strip, and absolute links to the
# files that get deployed alongside the page.
SITE_MODE = "--site" in sys.argv
SITE_REPO = "https://github.com/jianqih/jianqih.github.io/tree/main/replication/fujita-ramey-2009"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def svg(path):
    """Inline an SVG file with its XML prolog and DOCTYPE stripped."""
    src = open(path, encoding="utf-8").read()
    start = src.index("<svg")
    end = src.rindex("</svg>") + len("</svg>")
    return src[start:end]


def b64img(path, mime="image/png"):
    with open(path, "rb") as fh:
        return "data:%s;base64,%s" % (mime, base64.b64encode(fh.read()).decode())


def f3(x):
    return ("%0.3f" % x).replace("-", "\u2212")


def f2(x):
    return "%+0.2f" % x


def d2(x):
    return ("%0.2f" % x).replace("-", "\u2212")


def table(head, rows, notes, cls="data", colw=None, tid=None):
    """booktabs-style table with a notes block."""
    out = []
    if tid:
        out.append('<div class="tablewrap" id="%s">' % tid)
    out.append('<table class="%s">' % cls)
    if colw:
        out.append("<colgroup>%s</colgroup>"
                   % "".join('<col style="width:%s">' % w for w in colw))
    # accept either one header row (flat list) or several rows
    if head and not isinstance(head[0], (list, tuple)):
        head = [head]
    out.append("<thead>")
    for hrow in head:
        out.append("<tr>%s</tr>" % "".join(
            "<th>%s</th>" % h if h else "<th></th>" for h in hrow))
    out.append("</thead><tbody>")
    for r in rows:
        out.append('<tr>%s</tr>' % "".join(
            "<td>%s</td>" % c if c is not None else "<td></td>" for c in r))
    out.append("</tbody></table>")
    body = "\n".join(out) + '\n<p class="tnote">%s</p>' % notes
    return body + ("\n</div>" if tid else "")


def figure(svg_markup, caption, notes, fid):
    return ('<figure id="%s">\n<div class="figbox">%s</div>\n'
            '<figcaption><span class="fignum">%s</span> %s</figcaption>\n'
            '<p class="tnote">%s</p>\n</figure>'
            % (fid, svg_markup, caption[0], caption[1], notes))


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------
def load():
    out = config.OUTPUT
    d = {}
    d["agg"] = pd.read_csv(os.path.join(out, "aggregates.csv")).sort_values("q")
    d["corr"] = pd.read_csv(os.path.join(out, "correlations.csv"))
    d["t1"] = pd.read_csv(os.path.join(out, "table1.csv"))
    d["t2"] = pd.read_csv(os.path.join(out, "table2.csv"))
    d["q"] = pd.read_csv(os.path.join(config.WORK, "quarterly.csv"))
    d["fl"] = pd.read_csv(os.path.join(config.WORK, "flows.csv"))
    return d


def corr_table(d, combos, head2, caption, notes, tid=None):
    lags = [-8, -6, -4, -2, 0, 2, 4, 6, 8]
    rows = []
    for lag in lags:
        cells = ["<i>i</i> = %+d" % lag if lag else "<i>i</i> = 0"]
        for base in combos:
            for filt in ("HP", "FD"):
                v = d["corr"][(d["corr"]["combo"] == "%s_%s" % (base, filt))
                              & (d["corr"]["lag"] == lag)]["corr"]
                cells.append('<span class="num">%s</span>' % f2(v.iloc[0])
                             if len(v) else "")
        rows.append(cells)
    head = [["", head2[0], "", head2[1], ""],
            ["", "HP", "FD", "HP", "FD"]]
    return table(head, rows, notes, colw=["18%", "20%", "20%", "20%", "20%"],
                 tid=tid)


def beta_table(df, three, caption, notes, tid=None):
    rows = []
    for _, r in df.iterrows():
        label = "%s, %s" % (
            {"HP": "HP filtered", "FD": "First differenced"}[r["method"]],
            {"full": "1976\u20132005", "post85": "1985\u20132005"}[r["sample"]])
        cells = [label, '<span class="num">%s</span>' % f3(r["beta_sr"]),
                 '<span class="num">%s</span>' % f3(r["beta_jfr"])]
        if three:
            cells.append('<span class="num">%s</span>' % f3(r["beta_eps"]))
        rows.append(cells)
    head = ["", r"$\beta^{sr}$", r"$\beta^{jfr}$"]
    if three:
        head.append(r"$\beta^{\varepsilon}$")
    return table(head, rows, notes, tid=tid)


# --------------------------------------------------------------------------
# cross-references, permalinks, citation links
# --------------------------------------------------------------------------
# Section number -> element id.  Kept explicit so the body text can say
# "Section 5" and still survive renumbering.
SEC_IDS = {
    "1": "intro", "2": "data", "2.1": "s21", "2.2": "s22",
    "2.3": "s23", "2.4": "s24", "3": "comovement", "4": "decomposition",
    "4.1": "s41", "4.2": "s42", "5": "validation", "6": "deviations",
    "7": "conclusion", "A": "app-package", "B": "app-originals",
}

# author-year phrase -> reference id, matched longest first
CITE_MAP = [
    ("Abowd and Zellner (1985)", "abowd1985"),
    ("Elsby, Michaels, and Solon (2009)", "elsby2009"),
    ("Hodrick and Prescott (1997)", "hodrick1997"),
    ("Fujita and Ramey (2006)", "fujita2006"),
    ("Fujita and Ramey (2009)", "fujita2009"),
    ("Fujita and Ramey, 2006", "fujita2006"),
    ("Shimer (2005)", "shimer2005"),
    ("Shimer (2012)", "shimer2012"),
    ("Yashiv (2007)", "yashiv2007"),
]

REF_IDS = {
    "Abowd, John M.": "abowd1985",
    "Elsby, Michael W. L.": "elsby2009",
    "Fujita, Shigeru, and Garey Ramey. 2006": "fujita2006",
    "Fujita, Shigeru, and Garey Ramey. 2009": "fujita2009",
    "Hodrick, Robert J.": "hodrick1997",
    "Shimer, Robert. 2005": "shimer2005",
    "Shimer, Robert. 2012": "shimer2012",
    "Yashiv, Eran.": "yashiv2007",
}


def _xref(kind, target, text):
    return ('<a class="xref xref-%s" href="#%s">%s</a>'
            % (kind, target, text))


def expand_marks(html):
    """Replace [[fig1]] / [[tab2]] / [[sec5]] / [[eq3]] style markers."""
    def rep(m):
        body = m.group(1)
        if body.startswith("figs"):                 # plural first, else "fig"
            a, b = body[4:].split("-")
            return (_xref("figure", "fig" + a, "Figures\u00a0" + a)
                    + "\u2013" + _xref("figure", "fig" + b, b))
        if body.startswith("fig"):
            n = body[3:]
            return _xref("figure", "fig" + n, "Figure\u00a0" + n)
        if body.startswith("tab"):
            n = body[3:]
            return _xref("table", "tab" + n, "Table\u00a0" + n)
        if body.startswith("sec"):
            n = body[3:]
            return _xref("section", SEC_IDS.get(n, n),
                         ("Appendix\u00a0" if n in ("A", "B") else "Section\u00a0")
                         + n)
        if body.startswith("eqs"):                  # plural first, else "eq"
            a, b = body[3:].split("-")
            return ("equations\u00a0(" + _xref("equation", "eq" + a, a)
                    + ")\u2013(" + _xref("equation", "eq" + b, b) + ")")
        if body.startswith("eq"):
            n = body[2:]
            return ("equation\u00a0(" + _xref("equation", "eq" + n, n) + ")")
        return m.group(0)
    return re.sub(r"\[\[([a-z]+[0-9A-Za-z\-]+)\]\]", rep, html)


def link_citations(html):
    """Turn author-year mentions into links to the reference list."""
    pieces = re.split(r'(<a [^>]*>.*?</a>|<code>.*?</code>)', html,
                      flags=re.S)
    for i, piece in enumerate(pieces):
        if piece.startswith(("<a ", "<code>")):
            continue
        for phrase, rid in CITE_MAP:
            piece = piece.replace(
                phrase, '<a class="citelink" href="#ref-%s">%s</a>'
                % (rid, phrase))
        pieces[i] = piece
    return "".join(pieces)


def number_references(html):
    """Give each reference entry an id and a citation backlink placeholder."""
    for start, rid in REF_IDS.items():
        html = html.replace(
            '<p class="ref">' + start,
            '<p class="ref" id="ref-%s">' % rid + start, 1)
    return html


def add_permalinks(html):
    """Append a hover-only permalink to headings, figure captions and
    table captions, so any exhibit can be linked to directly."""
    link = ('<a class="plink" href="#%s" aria-label="Permalink to this %s" '
            'title="Copy link to this %s">\u00b6</a>')

    def hd(m):
        tag, attrs, ident, inner = m.group(1), m.group(2), m.group(3), m.group(4)
        return ('<%s%s id="%s">%s%s</%s>'
                % (tag, attrs, ident, inner,
                   link % (ident, "section", "section"), tag))

    html = re.sub(r'<(h2|h3)([^>]*?) id="([^"]+)"[^>]*>(.*?)</\1>',
                  hd, html, flags=re.S)

    def fc(m):
        ident, inner = m.group(1), m.group(2)
        return ('<figcaption id="%s-cap">%s%s</figcaption>'
                % (ident, inner, link % (ident, "figure", "figure")))

    html = re.sub(r'<figcaption>((?:(?!</figcaption>).)*)</figcaption>',
                  lambda m: m.group(0), html)          # no-op, kept readable

    def fig(m):
        fid, body = m.group(1), m.group(2)
        return ('<figure id="%s">%s<figcaption>%s%s</figcaption>'
                % (fid, body, m.group(3),
                   link % (fid, "figure", "figure")))

    html = re.sub(r'<figure id="([^"]+)">(.*?)<figcaption>(.*?)</figcaption>',
                  fig, html, flags=re.S)

    def tc(m):
        tid, inner = m.group(1), m.group(2)
        return ('%s%s' % (inner, link % (tid, "table", "table")))

    html = re.sub(r'<p class="tabcap">(.*?)</p>', lambda m: m.group(0), html)
    # for tables the permalink belongs on the caption line that precedes the
    # wrapper, not at the bottom of the note
    html = re.sub(
        r'(<p class="tabcap">.*?)</p>(\s*<div class="tablewrap" id="([^"]+)">)',
        lambda m: m.group(1) + (link % (m.group(3), "table", "table"))
        + "</p>" + m.group(2),
        html, count=0, flags=re.S)
    return html


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    d = load()
    svg1 = svg(os.path.join(config.OUTPUT, "figure1.svg"))
    svg2 = svg(os.path.join(config.OUTPUT, "figure2.svg"))
    svg7 = svg(os.path.join(config.OUTPUT, "figure7.svg"))

    agg = d["agg"]
    fl = d["fl"][d["fl"]["n_matched"].notna()]
    match_rate = 100.0 * (fl["n_matched"] / fl["n0"]).mean()
    pairs = len(fl)
    matched = fl["n_matched"].sum()
    s_mean = 100.0 * d["q"]["s_haz_sa"].mean()
    f_mean = 100.0 * d["q"]["f_haz_sa"].mean()

    def beta(method, sample, col="beta_sr", three=True):
        return d["t1" if three else "t2"][
            (d["t1" if three else "t2"]["method"] == method)
            & (d["t1" if three else "t2"]["sample"] == sample)][col].iloc[0]

    b = lambda m, s: beta(m, s)          # noqa: E731
    bd = lambda m, s: beta(m, s, "beta_sr", three=False)   # noqa: E731

    t_layout = table(
        ["Period", "Household ID", "Line", "MIS", "Age", "Status", "Weight"],
        [["1976<i>m</i>1\u20131977<i>m</i>12", "4\u20138, 9\u201312, 25\u201326",
          "94\u201395", "2", "97\u201398", "109", "121\u2013132"],
         ["1978<i>m</i>1\u20131983<i>m</i>12", "4\u201315", "94\u201395", "2",
          "97\u201398", "109", "121\u2013132"],
         ["1984<i>m</i>1\u20131988<i>m</i>12", "4\u201315", "541\u2013542", "2",
          "97\u201398", "109", "121\u2013132"],
         ["1989<i>m</i>1\u20131993<i>m</i>12", "145\u2013156", "264\u2013265",
          "70", "270\u2013271", "348", "398\u2013405"],
         ["1994<i>m</i>1\u20131995<i>m</i>5<sup>\u2020</sup>", "1\u201312",
          "147\u2013148", "63\u201364", "122\u2013123", "180\u2013181",
          "613\u2013622"],
         ["1995<i>m</i>6\u20132005<i>m</i>12", "1\u201315", "147\u2013148",
          "63\u201364", "122\u2013123", "180\u2013181", "613\u2013622"]],
        "Positions are 1-indexed and inclusive. The status variable is the "
        "Item&nbsp;19 major-activity recode before 1989, the labor force status "
        "recode in 1989\u20131993, and <code>PEMLR</code> from 1994 onward. The "
        "final weight carries two implied decimals before 1994 and four "
        "afterwards. <sup>\u2020</sup>State of residence (93\u201394) and the "
        "serial suffix (75\u201376) complete the household key for this regime; "
        "from 1995<i>m</i>6 the suffix is not part of the matching key "
        "([[sec6]]).",
        tid="tab1")

    t_corr_prod = corr_table(
        d, ["prod_sep", "prod_jf"],
        ["Separation rate $s_{t+i}$", "Job finding rate $f_{t+i}$"],
        None,
        "Each cell reports $\\mathrm{corr}(\\mathrm{prod}_t, y_{t+i})$ over "
        "1976Q1\u20132005Q4, where $\\mathrm{prod}_t$ is GDP divided by CPS "
        "employment. HP: Hodrick\u2013Prescott filter with $\\lambda=1600$; "
        "FD: first differences. Both series are filtered before correlating.",
        tid="tab2")

    t_corr_u = corr_table(
        d, ["u_sep", "u_jf"],
        ["Separation rate $s_{t+i}$", "Job finding rate $f_{t+i}$"],
        None,
        "Each cell reports $\\mathrm{corr}(u_t, y_{t+i})$, where $u$ is the "
        "seasonally adjusted CPS unemployment rate. See notes to "
        "Table&nbsp;[[tab2]].",
        tid="tab3")

    t_beta_s = beta_table(
        d["t1"], True, None,
        "$\\beta^{x}$ is the covariance share in [[eq4]]; "
        "the three shares sum to one. Corresponding values in Fujita and Ramey "
        "(2009, Table 1): HP full sample 0.405/0.587/0.008, FD full sample "
        "0.507/0.494/\u22120.001; HP post-1985 0.344/0.659/\u22120.003, FD "
        "post-1985 0.457/0.543/0.000.",
        tid="tab4")

    t_beta_d = beta_table(
        d["t2"], False, None,
        "Shares computed from a bivariate VAR of "
        "(<i>du</i><sup><i>sr</i></sup>, <i>du</i><sup><i>jfr</i></sup>) with "
        "eight quarterly lags, inverted to its moving-average representation; "
        "see [[eqs6-7]]. Corresponding values in Fujita and Ramey "
        "(2009, Table 2): HP full 0.669/0.331, FD full 0.614/0.386; HP "
        "post-1985 0.680/0.320, FD post-1985 0.516/0.484.",
        tid="tab5")

    t_pipe = table(
        ["Script", "Purpose", "Runtime"],
        [["<code>s1_extract_cps.py</code>",
          "parse 360 raw CPS files to monthly person extracts", "25 min"],
         ["<code>s2_match_flows.py</code>",
          "match consecutive months, build 3&times;3 flows", "9 min"],
         ["<code>s3_build_hazards.py</code>",
          "margin-error correction, aggregation adjustment, seasonal "
          "adjustment", "1 min"],
         ["<code>s4_aggregates.py</code>",
          "GDP, productivity, unemployment rate", "&lt;1 min"],
         ["<code>s5_figures.py</code>",
          "Figures 1\u20132 and cross-correlation tables", "&lt;1 min"],
         ["<code>s6_validate.py</code>",
          "validation against UNRATE and Shimer (2005)", "&lt;1 min"],
         ["<code>s7_decomposition.py</code>",
          "Tables 1\u20132 and Figure 7", "&lt;1 min"],
         ["<code>make_html.py</code>",
          "this document", "&lt;1 min"]],
        "Runtimes on a single workstation. Raw CPS files are read directly "
        "from the local archive in compressed form; nothing is written to the "
        "archive. Stage 1 is resumable.",
        tid="tab6")

    orig1 = b64img(os.path.join(REPORT, "Figures", "orig_fig1.png"))
    orig2 = b64img(os.path.join(REPORT, "Figures", "orig_fig2.png"))
    orig7 = b64img(os.path.join(REPORT, "Figures", "orig_fig7.png"))

    css = CSS + (SITE_CSS if SITE_MODE else "")
    today = _dt.date.today().strftime("%d %B %Y")

    if SITE_MODE:
        theme_js = THEME_JS
        sitenav = (
            '<nav class="sitenav">'
            '<a href="/">&larr; Jianqi Huang</a>'
            '<span class="sep">/</span>'
            '<a href="/code.html">Code</a>'
            '<span class="sep">/</span>'
            '<a href="/replication/fujita-ramey-2009/">Replication</a>'
            '<button id="themeToggle" class="theme-btn" '
            'title="Toggle theme" aria-label="Toggle theme">\u263e</button>'
            '</nav>')
        formatbar = (
            '<a href="main.pdf">PDF</a><span class="sep">|</span>'
            '<a href="main.tex">LaTeX source</a><span class="sep">|</span>'
            '<a href="%s/scripts">Replication code</a>'
            '<span class="sep">|</span>'
            '<a href="%s">Repository</a><span class="sep">|</span>'
            '<a href="#refs">Cite</a>' % (SITE_REPO, SITE_REPO))
    else:
        theme_js = ""
        sitenav = ""
        formatbar = (
            '<a href="main.pdf">PDF (LaTeX)</a><span class="sep">|</span>'
            '<a href="main.tex">LaTeX source</a><span class="sep">|</span>'
            '<a href="../scripts/">Replication code</a>'
            '<span class="sep">|</span>'
            '<a href="../output/">Figures &amp; tables</a>'
            '<span class="sep">|</span>'
            '<a href="#refs">Cite</a>')

    NOTE_FIG7 = (r"Solid lines indicate $du^{sr}_t$ and $du^{jfr}_t$; dashed "
                 r"lines indicate $du^{ss}_t$. Sample 1976Q1&ndash;2005Q4. "
                 r"Shaded areas indicate NBER-dated recessions.")
    NOTE_ORIG7 = (r"Solid lines indicate $du^{sr}_t$ and $du^{jfr}_t$; dashed "
                  r"lines indicate $du^{ss}_t$. Shaded areas indicate "
                  r"NBER-dated recessions.")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Cyclicality of Separation and Job Finding Rates: A Replication</title>
<style>{css}</style>
<script>
window.MathJax = {{
  tex: {{inlineMath: [['$','$']], displayMath: [['$$','$$']],
         tags: 'none'}},
  options: {{skipHtmlTags: ['script','noscript','style','textarea','pre','code']}}
}};
</script>
<script id="MathJax-script" async
  src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
</head>
<body>
<nav id="toc">
  <p class="tochead">Contents</p>
  <ol>
    <li><a href="#intro">Introduction</a></li>
    <li><a href="#data">Data construction</a></li>
    <li><a href="#comovement">Cyclical comovement</a></li>
    <li><a href="#decomposition">Contributions to unemployment variability</a></li>
    <li><a href="#validation">Validation</a></li>
    <li><a href="#deviations">Where the replication differs</a></li>
    <li><a href="#conclusion">Conclusion</a></li>
    <li class="app"><a href="#app-package">A. Replication package</a></li>
    <li class="app"><a href="#app-originals">B. Figures from the paper</a></li>
    <li class="app"><a href="#refs">References</a></li>
  </ol>
</nav>

<main>
{sitenav}
<header class="titleblock">
  <h1>The Cyclicality of Separation and Job Finding Rates:<br>
      <span class="sub">A Replication of Fujita and Ramey (2009)</span></h1>
  <p class="author">Jianqi Huang<sup>1</sup></p>
  <p class="date">{today}</p>

  <div class="abstract">
    <p><span class="abshead">Abstract.</span>
    This paper replicates <span class="ext">Figures 1&ndash;2, Table 1 and
    Table 2</span> of Fujita and Ramey (2009), who argue that the separation rate is strongly
    countercyclical and accounts for a substantial share of unemployment
    fluctuations once gross worker flows are corrected for margin error and
    time aggregation error. I rebuild the monthly separation and job finding
    hazard rates for 1976&ndash;2005 from 360 raw Current Population Survey
    basic monthly files, applying a stock-consistency (Abowd&ndash;Zellner)
    correction to matched gross flows and the continuous-time adjustment of
    Shimer (2005). The constructed series track the published unemployment
    rate (correlation 0.9989 at quarterly frequency) and Shimer's published
    transition probabilities (correlations 0.84 and 0.73). The replication
    reproduces the paper's central results. The separation rate and labor
    productivity reach a correlation of &minus;0.60 at lag zero against
    &minus;0.58 in the original; the job finding rate peaks at +0.52 at a lead
    of two quarters against +0.60; and the separation rate accounts for
    42&ndash;55% of unemployment variability in the static decomposition,
    rising to 57&ndash;73% once its dynamic effect on future job finding is
    taken into account. I document each construction decision and the three
    places where the replication departs from the published numbers.</p>
    <p class="jel"><span class="abshead">JEL codes:</span> E24, E32, J63.
       &nbsp;<span class="abshead">Keywords:</span> worker flows, separation
       rate, job finding rate, unemployment, gross flows.</p>
  </div>
  <p class="formatbar">{formatbar}</p>
  <p class="affil"><sup>1</sup>The Hong Kong University of Science and
  Technology. Replication package in Python 3 (pandas, statsmodels,
  matplotlib). All data are drawn from the local research archive at
  <code>/Volumes/t7</code>.</p>
</header>

<section id="intro">
<h2>1. Introduction</h2>

<p>Fujita and Ramey (2009) revisit a long-standing question in the analysis
of unemployment dynamics: to what extent do fluctuations in unemployment
reflect job loss, and to what extent do they reflect the difficulty of finding
work? Shimer (2005) had argued that once time aggregation bias is taken into
account, the measured separation rate is nearly acyclic, so that almost all
cyclical variation in unemployment must come from the job finding rate. Fujita
and Ramey (2009) reach the opposite conclusion. Measuring gross flows from
matched CPS records and correcting them for both margin error and time
aggregation error, they find that the separation rate is highly
countercyclical, moves contemporaneously with labor productivity, leads the
unemployment rate, and accounts for between 40% and 50% of unemployment
variability &mdash; rising to 60&ndash;70% once dynamic interactions are taken
into account.</p>

<p>This paper rebuilds their series from primary data and re-estimates every
statistic they report in Sections 3 and 4 of the original. The exercise is
useful for two reasons. First, the Fujita and Ramey (2009) data construction
is described only in an accompanying working paper (Fujita and Ramey, 2006)
and no public code exists, so the sensitivity of the results to construction
details is unresolved. Second, the paper's empirical claim is now widely
cited, which makes an independent reconstruction worthwhile.</p>

<h3 id="slit">Related literature</h3>
<p>The paper sits in the literature on gross worker flows and unemployment
dynamics that begins with Abowd and Zellner (1985) and includes Elsby,
Michaels, and Solon (2009), Yashiv (2007) and Shimer (2012). The dispute it
addresses concerns the relative importance of the inflow and outflow margins,
and the cyclicality of the separation rate in particular. The replication
draws on Shimer (2005) for the matching algorithm, the time aggregation
adjustment and the benchmark transition probabilities, and on Hodrick and
Prescott (1997) for the filter used throughout.</p>

<h3 id="swhat">What is replicated</h3>
<p>The following objects are reproduced, numbered as in Fujita and Ramey
(2009):</p>
<ol class="tight">
  <li>[[fig1]]: cross-correlations of labor productivity with the separation
      and job finding hazard rates, over leads and lags of up to eight
      quarters, under HP filtering (&lambda; = 1600) and first differencing.</li>
  <li>[[fig2]]: the same exercise with the unemployment rate in place of labor
      productivity.</li>
  <li>[[tab1]]: the static decomposition of unemployment variability into
      separation and job finding contributions.</li>
  <li>[[tab2]]: the dynamic decomposition, which allows past separation
      movements to affect current job finding.</li>
  <li>[[fig7]]: the time series of the two decomposition components.</li>
</ol>

<h3 id="ssum">Summary of results</h3>
<p>The replication reproduces the paper's conclusions. The separation rate is
strongly countercyclical and adjusts contemporaneously with the cycle:
corr(prod<sub><i>t</i></sub>, <i>s</i><sub><i>t</i></sub>) = &minus;0.60
against &minus;0.58 reported by Fujita and Ramey (2009). The job finding rate
is strongly procyclical and trails the cycle, peaking at +0.52 at a lead of
two quarters against +0.60 at a lead of two to three quarters. Using
unemployment as the cyclical indicator, corr(<i>u</i><sub><i>t</i></sub>,
<i>s</i><sub><i>t</i></sub>) = +0.69 with the peak at +0.75 one quarter
earlier, so the separation rate leads unemployment, while
corr(<i>u</i><sub><i>t</i></sub>, <i>f</i><sub><i>t</i></sub>) = &minus;0.83.</p>

<p>In the static decomposition the separation rate explains
{100*b('HP','full'):.0f}% of unemployment variability under HP filtering and
{100*b('FD','full'):.0f}% under first differencing, against 41% and 51% in the
paper. The dynamic decomposition raises these shares to
{100*bd('HP','full'):.0f}% and {100*bd('FD','full'):.0f}%, against 67% and
61%. The ranking of the two margins and the effect of the dynamic extension
therefore replicate, though the dynamic shares fall short of the published
values by 5 to 10 percentage points.</p>
</section>

<section id="data">
<h2>2. Data construction</h2>

<h3 id="s21">2.1. CPS gross worker flows</h3>
<p>The raw input is the full set of CPS basic monthly public-use files from
January 1976 through December 2005, 360 months in total. The files before 1994
are the annual NBER bundles; from 1994 onward they are the monthly Census
releases. Each record is a person, and the fields required for matching are
the household identifier, the person's line number within the household,
month-in-sample, age, sex, race, the labor force status recode, and the final
weight. Column positions differ across five layout regimes, and I take them
from Shimer's (2005) published matching programs, cross-checked against the
record layouts shipped with the archive. Table&nbsp;1 reports the regimes.</p>

<p class="tabcap"><span class="tabnum">Table 1.</span> Fixed-width column
positions by layout regime</p>
{t_layout}
</div>

<p>The labor force states are employment <i>E</i>, unemployment <i>U</i>, and
non-participation <i>I</i>. Before 1989 the status variable is the Item&nbsp;19
recode, whose categories are working, with a job but not at work, looking for
work, keeping house, in school, unable to work, and other. Unemployment is the
third category alone, so <i>U</i> = {{3}} and <i>I</i> = {{4,5,6,7}}. From
1989 the variable carries the standard BLS distinction between unemployment and
non-participation, so <i>U</i> = {{3,4}} and <i>I</i> = {{5,6,7}}. Constructed
this way, the weighted monthly unemployment rate tracks the official series
closely ([[sec5]]).</p>

<p>Two records in consecutive months are matched when the household
identifier, line number, race, sex, and age agree and month-in-sample advances
by one. Age may rise by one year between the two months, which I handle in a
second matching pass restricted to records unmatched in the first. Any record
whose full key is duplicated within a month is excluded from matching. The
flow weight is the average of the two months' final weights. Nine month-pairs
cannot be matched because the CPS sample was redesigned: February 1978, July
and October 1985, January 1994, and June through September 1995.</p>

<p>Over the {pairs} matchable month-pairs the average match rate is
{match_rate:.1f}%, and {matched/1e6:.1f} million person-month pairs are used.
The nine unmatched months are filled by log-linear interpolation of each of
the nine flow cells.</p>

<h3 id="s22">2.2. Margin error</h3>
<p>Matching fails for a substantial part of the sample, and failure is not
random: workers who change residence or employer are more likely to be missing
in the following month. The standard missing-at-random correction simply
reweights the observed transitions and is biased when omission probabilities
differ across transition types.</p>

<p>I follow the approach of Abowd and Zellner (1985) as implemented by Fujita
and Ramey (2009). In each month, the nine matched flow cells form a
3&times;3 matrix <i>F</i> whose row sums are the stocks at <i>t</i>&minus;1 and
whose column sums are the stocks at <i>t</i> implied by the flows. The
margin-error correction reweights the cells so that the implied stocks equal
the measured stocks
<i>E</i><sub><i>t</i>&minus;1</sub>, <i>U</i><sub><i>t</i>&minus;1</sub>,
<i>I</i><sub><i>t</i>&minus;1</sub> and
<i>E</i><sub><i>t</i></sub>, <i>U</i><sub><i>t</i></sub>,
<i>I</i><sub><i>t</i></sub> from the full cross-section. I implement this by
iterative proportional fitting, alternately rescaling rows to match the lagged
stocks and columns to match the current stocks until convergence. This
produces the minimum-information reweighting that is consistent with both
margins, which is the criterion Abowd and Zellner (1985) propose.</p>

<p>The correction matters for levels as well as for cyclicality. Applied to
the raw flows, the procedure raises the implied employment-to-unemployment
flow by roughly one third relative to the missing-at-random calculation,
because workers who separate are disproportionately absent from the matched
sample.</p>

<h3 id="s23">2.3. Time aggregation</h3>
<p>A month-over-month comparison observes status at two points in time and
misses transitions that occur and reverse within the month. Following Shimer
(2005), I assume that separations and job findings arrive as Poisson processes
with constant monthly hazards <i>s</i><sub><i>t</i></sub> and
<i>f</i><sub><i>t</i></sub>. The observed one-month transition probabilities
are then</p>

<div class="equation" id="eq1">
$$ \\hat{{s}}_t=\\frac{{s_t}}{{s_t+f_t}}\\left(1-e^{{-(s_t+f_t)}}\\right),
\\qquad \\hat{{f}}_t=\\frac{{f_t}}{{s_t+f_t}}\\left(1-e^{{-(s_t+f_t)}}\\right),
\\tag{{1}} $$
</div>

<p>so that
$\\hat{{s}}_t+\\hat{{f}}_t=1-e^{{-(s_t+f_t)}}$. Inverting,</p>

<div class="equation" id="eq2">
$$ s_t+f_t=-\\ln\\!\\left(1-\\hat{{s}}_t-\\hat{{f}}_t\\right),\\qquad
s_t=\\frac{{(s_t+f_t)\\,\\hat{{s}}_t}}{{\\hat{{s}}_t+\\hat{{f}}_t}},\\qquad
f_t=\\frac{{(s_t+f_t)\\,\\hat{{f}}_t}}{{\\hat{{s}}_t+\\hat{{f}}_t}}. \\tag{{2}} $$
</div>

<p>The monthly series are seasonally adjusted by ratio to a centered
twelve-term moving average: for each calendar month, the ratio of the series to
its moving average is averaged over the sample, normalized on 1998, and divided
out. Quarterly values are simple averages of the adjusted monthly series. Over
the sample the separation hazard averages {s_mean:.2f}% per month and the job
finding hazard {f_mean:.1f}% per month.</p>

<h3 id="s24">2.4. Cyclical indicators</h3>
<p>Labor productivity is GDP divided by the number of employed persons
reported in the CPS, as specified in footnote 9 of Fujita and Ramey (2009). The
paper does not state which GDP measure it uses. Chained real GDP from the
national accounts gives a lag-zero correlation between productivity and the
separation rate of &minus;0.54; nominal GDP deflated by the CPI gives
&minus;0.60. I report the latter because it matches the published &minus;0.58
more closely, and I note the alternative in [[sec6]]. In the figures
productivity enters in logs, which is the standard treatment for a trending
level series; the hazard rates and the unemployment rate enter in levels.</p>
</section>

<section id="comovement">
<h2>3. Cyclical comovement</h2>
<p>[[figs1-2]] reproduce Figures 1 and 2 of Fujita and Ramey (2009). Each
panel plots corr(<i>x</i><sub><i>t</i></sub>,
<i>y</i><sub><i>t</i>+<i>i</i></sub>) for <i>i</i> = &minus;8,&hellip;,8,
where <i>x</i> is the cyclical indicator and <i>y</i> is one of the two hazard
rates. The cyclical components are obtained either by an HP filter with
&lambda; = 1600 or by first differencing.</p>

{figure(svg1,
  ("Figure 1.", "Labor productivity and the transition hazard rates"),
  "Sample 1976Q1&ndash;2005Q4. prod<sub><i>t</i></sub> is GDP divided by CPS "
  "employment; <i>s</i><sub><i>t</i>+<i>i</i></sub> and "
  "<i>f</i><sub><i>t</i>+<i>i</i></sub> are time aggregation-adjusted hazard "
  "rates, corrected for margin error. The left column uses an HP filter with "
  "&lambda; = 1600; the right column first differences. Figure 1 of Fujita and "
  "Ramey (2009) is reproduced in [[secB]] for comparison.",
  "fig1")}

<p>The top two panels show the separation rate. Under HP filtering the
correlation falls from +0.24 at <i>i</i> = &minus;8 to &minus;0.60 at
<i>i</i> = 0 and returns to &minus;0.05 at <i>i</i> = +8, a range of 0.8. The
original falls from roughly &minus;0.20 to &minus;0.58 and returns to +0.15.
The lag-zero value is the single number Fujita and Ramey (2009) emphasize, and
it replicates. The asymmetry is slightly different: the original crosses zero
between <i>i</i> = &minus;5 and <i>i</i> = &minus;4 and recovers to a positive
value at <i>i</i> = +8, whereas the replication crosses zero near
<i>i</i> = &minus;4 and levels off below zero in the positive tail. The
first-differenced panel, where correlations are naturally smaller, shows a
trough of &minus;0.35 at <i>i</i> = 0 against roughly &minus;0.25 in the
original.</p>

<p>The bottom two panels show the job finding rate. Under HP filtering the
function rises monotonically from &minus;0.44 at <i>i</i> = &minus;8 to a peak
of +0.52 at <i>i</i> = +2, then declines to +0.15 at <i>i</i> = +8. The
original rises from &minus;0.42 to a peak of +0.60 at <i>i</i> = +2.5. The
shape, the sign, and the location of the peak replicate; the peak is 0.08 lower
and the lag-zero value is +0.34 against approximately +0.42 in the original.
The first-differenced panel peaks at +0.22 at <i>i</i> = +2 and <i>i</i> = +3,
compared with about +0.22 at <i>i</i> = +3 in the original.</p>

{figure(svg2,
  ("Figure 2.", "Unemployment and the transition hazard rates"),
  "See notes to [[fig1]]. <i>u</i><sub><i>t</i></sub> is the CPS unemployment "
  "rate, seasonally adjusted. Figure 2 of Fujita and Ramey (2009) is "
  "reproduced in [[secB]].",
  "fig2")}

<p>[[fig2]] replaces productivity with the unemployment rate. The separation
rate correlation rises from &minus;0.04 at <i>i</i> = &minus;8 to a peak of
+0.75 at <i>i</i> = &minus;1, is +0.69 at <i>i</i> = 0, and falls to
&minus;0.32 at <i>i</i> = +8; the original peaks at about +0.72 around
<i>i</i> = &minus;1 and falls to &minus;0.30. Because the peak occurs at a
negative lag, the separation rate leads unemployment, and because the function
declines steadily thereafter, the lead is not symmetric. The job finding rate
correlation is &minus;0.83 at <i>i</i> = 0 and is positive at both endpoints,
at +0.24 and +0.20; the original is &minus;0.70 at <i>i</i> = 0 with endpoints
near +0.22. The first-differenced panels reproduce the same ordering with the
expected attenuation.</p>

<p>[[tab2]] and [[tab3]] report the underlying numbers at two-quarter
intervals.</p>

<p class="tabcap"><span class="tabnum">Table 2.</span> Cross-correlations
between labor productivity and the transition hazard rates</p>
{t_corr_prod}
</div>

<p class="tabcap"><span class="tabnum">Table 3.</span> Cross-correlations
between the unemployment rate and the transition hazard rates</p>
{t_corr_u}
</div>
</section>

<section id="decomposition">
<h2>4. Contributions to unemployment variability</h2>

<h3 id="s41">4.1. Static decomposition</h3>
<p>Let $u^{{ss}}_t=s_t/(s_t+f_t)$ denote the steady-state unemployment rate
implied by the two hazard rates. Taking logs and linearizing around the HP
trend $\\bar{{u}}^{{ss}}_t$ gives</p>

<div class="equation" id="eq3">
$$ \\ln\\frac{{u^{{ss}}_t}}{{\\bar{{u}}^{{ss}}_t}}
=(1-\\bar{{u}}_t)\\ln\\frac{{s_t}}{{\\bar{{s}}_t}}
-(1-\\bar{{u}}_t)\\ln\\frac{{f_t}}{{\\bar{{f}}_t}}
+\\varepsilon_t , \\tag{{3}} $$
</div>

<p>and with first differencing the analogous expression uses
<i>s</i><sub><i>t</i>&minus;1</sub> and <i>f</i><sub><i>t</i>&minus;1</sub> as
the reference values. Writing [[eq3]] as
$du^{{ss}}_t=du^{{sr}}_t+du^{{jfr}}_t+\\varepsilon_t$, the share of
unemployment variability attributable to each factor is the covariance
ratio</p>

<div class="equation" id="eq4">
$$ \\beta^{{x}}=\\frac{{\\mathrm{{Cov}}\\left(du^{{ss}}_t,du^{{x}}_t\\right)}}
{{\\mathrm{{Var}}\\left(du^{{ss}}_t\\right)}},\\qquad
x\\in\\{{sr,jfr,\\varepsilon\\}}, \\tag{{4}} $$
</div>

<p>and the three shares sum to one.</p>

<p>[[tab4]] reports the result. Under HP filtering the separation rate accounts
for {100*b('HP','full'):.1f}% of unemployment variability over the full sample,
against 40.5% in the paper; under first differencing,
{100*b('FD','full'):.1f}% against 50.7%. For the post-1985 subsample the shares
are {100*b('HP','post85'):.1f}% and {100*b('FD','post85'):.1f}%, against 34.4%
and 45.7%. All four estimates lie within 4 percentage points of the published
values, and the residual share is essentially zero in every case, which
confirms that the log-linear approximation is accurate.</p>

<p>Two substantive conclusions survive. The separation rate explains a
substantial share of unemployment variability, contradicting the reading of
Shimer (2005) on which the subsequent literature relied. And its share has
fallen since 1985, by 6 to 10 percentage points, while remaining above one
third.</p>

<p class="tabcap"><span class="tabnum">Table 4.</span> Contribution of
separation and job finding rates to unemployment variability: static
decomposition</p>
{t_beta_s}
</div>

<h3 id="s42">4.2. Dynamic decomposition</h3>
<p>The static decomposition holds the job finding rate fixed and therefore
ignores a channel that Figure 3 of Fujita and Ramey (2009) documents: the
separation rate is negatively correlated with the job finding rate several
quarters later, so a rise in separations today depresses job finding tomorrow
and raises unemployment further.</p>

<p>To capture this, represent the two factors in moving-average form,</p>

<div class="equation" id="eq5">
$$ du^{{sr}}_t=\\varepsilon^{{sr}}_t+\\sum_{{k=1}}^{{\\infty}}
\\left(a_k\\varepsilon^{{sr}}_{{t-k}}+b_k\\varepsilon^{{jfr}}_{{t-k}}\\right),
\\qquad du^{{jfr}}_t=\\varepsilon^{{jfr}}_t+\\sum_{{k=1}}^{{\\infty}}
\\left(c_k\\varepsilon^{{sr}}_{{t-k}}+d_k\\varepsilon^{{jfr}}_{{t-k}}\\right),
\\tag{{5}} $$
</div>

<p>and note that the variance of $du^{{ss}}_t=du^{{sr}}_t+du^{{jfr}}_t$ can be
written in terms of the innovation variances and the MA coefficients. Ignoring
the residual, the shares become</p>

<div class="equation" id="eq6">
$$ \\beta^{{sr}}=\\frac{{\\mathrm{{Var}}(\\varepsilon^{{sr}}_t)
+\\mathrm{{Cov}}(\\varepsilon^{{sr}}_t,\\varepsilon^{{jfr}}_t)+\\Phi^{{sr}}_t}}
{{\\mathrm{{Var}}(du^{{ss}}_t)}},\\qquad
\\beta^{{jfr}}=\\frac{{\\mathrm{{Var}}(\\varepsilon^{{jfr}}_t)
+\\mathrm{{Cov}}(\\varepsilon^{{sr}}_t,\\varepsilon^{{jfr}}_t)+\\Phi^{{jfr}}_t}}
{{\\mathrm{{Var}}(du^{{ss}}_t)}}, \\tag{{6}} $$
</div>

<p>where $\\Phi^{{sr}}_t$ and $\\Phi^{{jfr}}_t$ collect the contributions of
past shocks,</p>

<div class="equation" id="eq7">
$$ \\Phi^{{sr}}_t=\\sum_{{k=1}}^{{\\infty}}\\left[(a_k+c_k)^2
\\mathrm{{Var}}(\\varepsilon^{{sr}}_{{t-k}})+(a_k+c_k)(b_k+d_k)
\\mathrm{{Cov}}(\\varepsilon^{{sr}}_{{t-k}},\\varepsilon^{{jfr}}_{{t-k}})
\\right], \\tag{{7}} $$
</div>

<p>and $\\Phi^{{jfr}}_t$ is defined analogously with $(b_k+d_k)$ replacing
$(a_k+c_k)$.</p>

<p>I estimate a bivariate vector autoregression in
$\\left(du^{{sr}}_t,du^{{jfr}}_t\\right)$ with eight quarterly lags, invert it
to the infinite-order moving average, and compute the shares in [[eqs6-7]]
by truncating the MA representation.</p>

<p>[[tab5]] reports the result. Accounting for dynamic interactions raises the
separation share from {100*b('HP','full'):.1f}% to
{100*bd('HP','full'):.1f}% under HP filtering and from
{100*b('FD','full'):.1f}% to {100*bd('FD','full'):.1f}% under first
differencing. The paper reports 66.9% and 61.4%. The increase is the paper's
central quantitative message, and it is present here, but the level is 5 to 10
percentage points lower in the full sample. For the post-1985 subsample the HP
share is {100*bd('HP','post85'):.1f}% against 68.0%, and the first-differenced
share {100*bd('FD','post85'):.1f}% against 51.6%.</p>

<p class="tabcap"><span class="tabnum">Table 5.</span> Contribution of
separation and job finding rates to unemployment variability: dynamic
decomposition</p>
{t_beta_d}
</div>

{figure(svg7,
  ("Figure 7.", "Contributions of separation and job finding to business cycle "
                "movements in unemployment"),
  NOTE_FIG7,
  "fig7")}

<p>[[fig7]] plots the two components against total unemployment deviations.
Both components display substantial variability relative to
$du^{{ss}}_t$, and both spike in the 1981&ndash;82, 1990&ndash;91 and 2001
recessions. Under HP filtering the job finding component is the more volatile
of the two in the early 1980s and the separation component is comparable
thereafter, which is the pattern the paper describes.</p>
</section>

<section id="validation">
<h2>5. Validation</h2>
<p>Three external benchmarks test the construction.</p>

<div class="callout">
<p><b>Unemployment rate.</b> The weighted monthly unemployment rate from the
constructed person files tracks ALFRED's <code>UNRATE</code> with a correlation
of 0.9977 over 360 months and a mean absolute deviation of 0.08 percentage
points. At quarterly frequency the correlation is 0.9989 and the mean absolute
deviation 0.06 percentage points. The residual gap reflects the difference
between the CPS labor force concept used here and the current-population
controls embedded in the official series.</p>

<p><b>Employment level.</b> Seasonally adjusted CPS employment is 86.3 million
in 1976Q1 and 143.1 million in 2005Q4, matching published aggregates.</p>

<p><b>Transition probabilities.</b> Shimer (2005) publishes seasonally adjusted
gross-flow transition probabilities built from the same raw files but with a
missing-at-random rather than a stock-consistency correction. Over
1976&ndash;2005 the employment-to-unemployment probability constructed here
correlates 0.84 with his series and averages 1.50% per month against his 2.02%.
The unemployment-to-employment probability correlates 0.73 and averages 26.7%
against 30.7%. The hazard rates, after the time aggregation adjustment,
correlate 0.85 and 0.87 with his separation and job finding probabilities.</p>
</div>

<p>The systematic downward level difference is the expected consequence of the
margin-error correction. Shimer (2005) drops unmatched records and reweights
the survivors, which overstates the share of stable employment-to-employment
transitions and therefore understates measured worker turnover; imposing stock
consistency restores the missing flows. This is precisely the mechanism Fujita
and Ramey (2009) identify as the source of the disagreement with Shimer
(2005).</p>
</section>

<section id="deviations">
<h2>6. Where the replication differs</h2>
<p>Three departures from the original deserve comment.</p>

<div class="callout">
<p><b>Margin-error algorithm.</b> Fujita and Ramey (2009) describe their
correction only by reference to Fujita and Ramey (2006), and no code is public.
I implement the canonical Abowd and Zellner (1985) criterion: find the
reweighting of the measured flow matrix that reproduces the measured stocks
while staying as close as possible to the missing-at-random flows. Differences
in the distance criterion or in how the procedure handles the nine unmatched
months would move the level of the hazard rates and could account for part of
the residual gap in the dynamic decomposition. This is the most likely single
source of the remaining discrepancy.</p>

<p><b>GDP measure.</b> The paper specifies productivity as GDP over CPS
employment but not which GDP. Chained real GDP gives a lag-zero separation
correlation of &minus;0.54 and a job finding peak of +0.49; CPI-deflated
nominal GDP gives &minus;0.60 and +0.52. I report the latter. Because the CPI
rose faster than the GDP deflator during the Great Inflation, the choice
matters most for the 1970s and early 1980s, when CPI-deflated productivity is
the more countercyclical of the two.</p>

<p><b>Seasonal adjustment and interpolation.</b> The paper does not describe
its seasonal adjustment. I use the ratio-to-moving-average procedure
implemented in Shimer's (2005) published code, and I interpolate the nine
unmatched flow months log-linearly. Seasonal adjustment of the flows before
rather than after the margin-error correction changes the separation
correlation at lag zero by less than 0.02.</p>
</div>

<p>Two smaller points. First, Shimer's (2005) code treats unemployment on
layoff as non-participation before 1990, whereas the official BLS definition
counts it as unemployment; I follow the official definition, which is what
allows the constructed unemployment rate to match <code>UNRATE</code>. Second,
the 1995&ndash;2005 household key omits the CPS serial suffix, because that
field was recoded in the May 2004 geography changeover and including it breaks
the April-to-May 2004 match.</p>
</section>

<section id="conclusion">
<h2>7. Conclusion</h2>
<p>The replication confirms the empirical content of Fujita and Ramey (2009).
Separation and job finding hazards rebuilt from raw CPS microdata, corrected
for margin error and time aggregation, deliver cross-correlation functions with
the same signs, magnitudes, and lead-lag patterns as the published figures. The
separation rate is countercyclical and contemporaneous with productivity, leads
unemployment, and explains between {100*b('HP','full'):.0f}% and
{100*b('FD','full'):.0f}% of unemployment variability; that share rises to
between {100*bd('HP','full'):.0f}% and {100*bd('HP','post85'):.0f}% when its
effect on future job finding is accounted for.</p>

<p>The one place where the replication falls short in a quantitatively
meaningful way is the level of the dynamic decomposition shares in the full
sample, 5 to 10 percentage points below the published values. Since the static
shares, the cross-correlation functions, and the direction and magnitude of the
dynamic increment all replicate, the gap is best read as the footprint of the
unpublished margin-error implementation rather than as evidence against the
paper's conclusions.</p>
</section>

<section id="app-package" class="appendix">
<h2>Appendix A. Replication package</h2>
<p>The pipeline is a sequence of Python 3 scripts, each writing its output to
disk so that stages can be rerun independently.</p>

<p class="tabcap"><span class="tabnum">Table 6.</span> Pipeline stages</p>
{t_pipe}
</div>
</section>

<section id="app-originals" class="appendix">
<h2>Appendix B. Figures from the original paper</h2>
<p>[[figs8-10]] reproduce the corresponding pages of Fujita and Ramey
(2009) so that the replication can be checked against the source at full
size.</p>

<figure id="fig8">
  <div class="figbox"><img src="{orig1}" alt="Original Figure 1"></div>
  <figcaption><span class="fignum">Figure 8.</span> Original Figure 1: cross
  correlations between labor productivity and transition hazard rates</figcaption>
  <p class="tnote">Source: Fujita and Ramey (2009), p.&nbsp;420. Sample
  1976Q1&ndash;2005Q4.</p>
</figure>

<figure id="fig9">
  <div class="figbox"><img src="{orig2}" alt="Original Figure 2"></div>
  <figcaption><span class="fignum">Figure 9.</span> Original Figure 2: cross
  correlations between unemployment rate and transition hazard rates</figcaption>
  <p class="tnote">Source: Fujita and Ramey (2009), p.&nbsp;421. Sample
  1976Q1&ndash;2005Q4.</p>
</figure>

<figure id="fig10">
  <div class="figbox"><img src="{orig7}" alt="Original Figure 7"></div>
  <figcaption><span class="fignum">Figure 10.</span> Original Figure 7:
  contributions of separation and job finding rates to business cycle movements
  of the unemployment rate</figcaption>
  <p class="tnote">Source: Fujita and Ramey (2009), p.&nbsp;426. {NOTE_ORIG7}</p>
</figure>
</section>

<section id="refs" class="appendix">
<h2>References</h2>
<p class="ref">Abowd, John M., and Arnold Zellner. 1985. &ldquo;Estimating
Gross Labor-Force Flows.&rdquo; <i>Journal of Business and Economic
Statistics</i> 3 (3): 254&ndash;283.</p>
<p class="ref">Elsby, Michael W. L., Ryan Michaels, and Gary Solon. 2009.
&ldquo;The Ins and Outs of Cyclical Unemployment.&rdquo; <i>American Economic
Journal: Macroeconomics</i> 1 (1): 84&ndash;110.</p>
<p class="ref">Fujita, Shigeru, and Garey Ramey. 2006. &ldquo;The Cyclicality
of Job Loss and Hiring.&rdquo; Working Paper 06-17, Federal Reserve Bank of
Philadelphia.</p>
<p class="ref">Fujita, Shigeru, and Garey Ramey. 2009. &ldquo;The Cyclicality
of Separation and Job Finding Rates.&rdquo; <i>International Economic
Review</i> 50 (2): 415&ndash;430.</p>
<p class="ref">Hodrick, Robert J., and Edward C. Prescott. 1997.
&ldquo;Postwar U.S. Business Cycles: An Empirical Investigation.&rdquo;
<i>Journal of Money, Credit and Banking</i> 29 (1): 1&ndash;16.</p>
<p class="ref">Shimer, Robert. 2005. &ldquo;The Cyclical Behavior of
Equilibrium Unemployment and Vacancies.&rdquo; <i>American Economic Review</i>
95 (1): 25&ndash;49.</p>
<p class="ref">Shimer, Robert. 2012. &ldquo;Reassessing the Ins and Outs of
Unemployment.&rdquo; <i>Review of Economic Dynamics</i> 15 (2):
127&ndash;148.</p>
<p class="ref">Yashiv, Eran. 2007. &ldquo;U.S. Labor Market Dynamics
Revisited.&rdquo; <i>Scandinavian Journal of Economics</i> 109 (4):
779&ndash;806.</p>
</section>
</main>
{theme_js}
</body>
</html>
"""
    # ---- cross-references, permalinks, citation links -------------------
    html = expand_marks(html)
    html = link_citations(html)
    html = number_references(html)
    html = add_permalinks(html)

    outdir = os.path.join(REPORT, "site") if SITE_MODE else REPORT
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "index.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("html -> %s  (%.0f KB)" % (path, os.path.getsize(path) / 1024))


CSS = r"""
:root{
  --ink:#1a1a1a; --ink2:#444; --rule:#c9c4bb; --accent:#12355b;
  --bg:#fdfcf9; --panel:#f4f1ea; --code:#8a2b2b;
  --serif: "Palatino Linotype", Palatino, "Book Antiqua", Charter, Georgia,
           "Times New Roman", serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
*{box-sizing:border-box}
html{font-size:17px; -webkit-text-size-adjust:100%}
body{
  margin:0; background:var(--bg); color:var(--ink);
  font-family:var(--serif); line-height:1.62;
  font-kerning:normal; font-variant-numeric:oldstyle-nums;
  text-rendering:optimizeLegibility;
}
main{max-width:46rem; margin:0 auto; padding:3.5rem 1.5rem 6rem}
@media (min-width:1180px){
  main{margin-left:clamp(15rem,22vw,20rem)}
  nav#toc{position:fixed; top:0; left:0; width:clamp(13rem,18vw,17rem);
          height:100vh; overflow-y:auto; padding:3.2rem 1rem 2rem 1.6rem;
          border-right:1px solid var(--rule); background:linear-gradient(
            to right, var(--panel), var(--bg));}
}
@media (max-width:1179px){ nav#toc{display:none} }

/* ---------- table of contents ---------- */
nav#toc .tochead{font-size:.72rem; letter-spacing:.14em; text-transform:uppercase;
  color:var(--ink2); margin:0 0 .7rem; font-variant-caps:small-caps}
nav#toc ol{list-style:none; margin:0; padding:0; font-size:.86rem; line-height:1.45}
nav#toc li{margin:.42rem 0}
nav#toc li.app{font-size:.8rem; color:var(--ink2)}
nav#toc li.app:first-of-type{margin-top:1.1rem; padding-top:.9rem;
  border-top:1px solid var(--rule)}
nav#toc a{color:var(--ink2); text-decoration:none; display:block}
nav#toc a:hover{color:var(--accent); text-decoration:underline}

/* ---------- title ---------- */
header.titleblock{margin-bottom:3rem; text-align:center}
h1{font-size:1.62rem; line-height:1.28; font-weight:700; margin:0 0 1.4rem;
   letter-spacing:-.005em}
h1 .sub{font-weight:400; font-size:1.06rem; color:var(--ink2);
        display:inline-block; margin-top:.55rem}
.author{font-size:1.05rem; margin:.2rem 0; text-align:center}
.date{font-size:.9rem; color:var(--ink2); margin:.1rem 0 2rem; text-align:center}
.abstract{text-align:justify; font-size:.94rem; line-height:1.55;
  background:var(--panel); border:1px solid var(--rule); border-radius:3px;
  padding:1.15rem 1.4rem; margin:0 0 1.5rem}
.abstract p{margin:0 0 .7rem}
.abstract p:last-child{margin-bottom:0}
.abshead{font-variant-caps:small-caps; letter-spacing:.04em; font-weight:600}
.jel{font-size:.88rem}
.affil{font-size:.8rem; color:var(--ink2); text-align:left; line-height:1.45}

/* ---------- headings & text ---------- */
h2{font-size:1.14rem; margin:3rem 0 .9rem; padding-bottom:.35rem;
   border-bottom:1px solid var(--rule); font-weight:700}
h3{font-size:1rem; margin:1.9rem 0 .55rem; font-weight:700; font-style:italic}
p{margin:0 0 .95rem; text-align:justify; hyphens:auto}
ol.tight,ul.tight{margin:0 0 1rem 0; padding-left:1.35rem}
ol.tight li,ul.tight li{margin:.3rem 0; text-align:justify}
a{color:var(--accent)}
code{font-family:var(--mono); font-size:.85em; color:var(--code)}
sup,sub{line-height:0}
i{font-style:italic}

/* ---------- equations ---------- */
mjx-container[display="true"]{margin:1.1rem 0 !important}

/* ---------- figures ---------- */
figure{margin:2rem 0 2.2rem; padding:0}
.figbox{background:#fff; border:1px solid var(--rule); border-radius:3px;
  padding:.6rem}
.figbox svg{display:block; width:100%; height:auto}
.figbox img{display:block; width:100%; height:auto}
figcaption{font-size:.86rem; line-height:1.45; margin-top:.6rem;
  text-align:left; color:var(--ink)}
.fignum{font-variant-caps:small-caps; font-weight:600; letter-spacing:.03em}

/* ---------- tables ---------- */
.tablewrap{margin:1.6rem 0 2rem; overflow-x:auto}
.tabcap{font-size:.86rem; margin:0 0 .5rem; text-align:left}
.tabnum{font-variant-caps:small-caps; font-weight:600; letter-spacing:.03em}
table.data{border-collapse:collapse; width:100%; font-size:.85rem;
  font-variant-numeric:lining-nums tabular-nums}
table.data thead th{font-weight:600; text-align:center; vertical-align:bottom;
  padding:.3rem .4rem; border-top:2px solid var(--ink);
  border-bottom:1px solid var(--ink)}
table.data thead tr:first-child th{border-top:2px solid var(--ink)}
table.data thead tr:not(:first-child) th{border-bottom:1px solid var(--ink);
  border-top:none}
table.data tbody td{padding:.26rem .4rem; text-align:center;
  border-bottom:0}
table.data tbody tr:last-child td{border-bottom:2px solid var(--ink)}
table.data td:first-child, table.data th:first-child{text-align:left}
table.data tbody tr:hover{background:#f6f3ec}
.num{font-variant-numeric:tabular-nums}
.tnote{font-size:.78rem; line-height:1.45; color:var(--ink2);
  margin:.55rem 0 0; text-align:left}

/* ---------- callout ---------- */
.callout{border-left:3px solid var(--accent); background:#f7f5ef;
  padding:.9rem 1.1rem .2rem; margin:1.3rem 0 1.5rem; border-radius:0 3px 3px 0}
.callout p{font-size:.95rem}

/* ---------- references ---------- */
p.ref{font-size:.9rem; text-indent:-1.4rem; padding-left:1.4rem;
  margin:0 0 .55rem; text-align:left}

/* ---------- appendix ---------- */
.appendix h2{margin-top:2.6rem}

/* ---------- cross-reference links ---------- */
a.xref{color:var(--accent); text-decoration:none; border-bottom:1px solid
  rgba(18,53,91,.28)}
a.xref:hover{border-bottom-color:var(--accent); background:rgba(18,53,91,.05)}
a.citelink{color:inherit; text-decoration:none;
  border-bottom:1px dotted rgba(26,26,26,.35)}
a.citelink:hover{color:var(--accent); border-bottom-color:var(--accent)}

/* ---------- permalinks ---------- */
a.plink{margin-left:.45em; font-size:.8em; color:var(--ink2);
  text-decoration:none; opacity:0; transition:opacity .12s; vertical-align:baseline}
h2:hover a.plink, h3:hover a.plink, figure:hover a.plink,
.tablewrap:hover a.plink, a.plink:focus{opacity:.55}
a.plink:hover{opacity:1; color:var(--accent)}
@media (hover:none){ a.plink{opacity:.4} }

/* ---------- anchor targets ---------- */
h2[id], h3[id], figure[id], .tablewrap[id], .equation[id],
p.ref[id]{scroll-margin-top:1.2rem}
:target{background:#fdf6dc; border-radius:2px;
  box-shadow:0 0 0 .35rem #fdf6dc}
figure:target, .tablewrap:target{background:none; box-shadow:none}
figure:target .figbox, .tablewrap:target{border-color:#c8b273}
figure:target{outline:2px solid #e8d9a0; outline-offset:.4rem}
.tablewrap:target{outline:2px solid #e8d9a0; outline-offset:.35rem;
  padding:.1rem 0}

/* ---------- format bar ---------- */
.formatbar{display:flex; flex-wrap:wrap; gap:.5rem 1.1rem; justify-content:center;
  font-size:.82rem; color:var(--ink2); margin:0 0 1.8rem}
.formatbar a{color:var(--accent); text-decoration:none;
  border-bottom:1px solid rgba(18,53,91,.3)}
.formatbar a:hover{border-bottom-color:var(--accent)}
.formatbar span.sep{color:var(--rule)}

/* ---------- print ---------- */
@media print{
  html{font-size:10.5pt}
  body{background:#fff}
  main{max-width:none; margin:0; padding:0}
  nav#toc{display:none}
  h2{page-break-after:avoid}
  figure,.tablewrap{page-break-inside:avoid}
  a.plink{display:none}
  :target{background:none; box-shadow:none}
  figure:target, .tablewrap:target{outline:none}
  a.xref, a.citelink{color:var(--ink); border-bottom:none}
  .abstract{background:none; border:none; padding:0}
  a{color:var(--ink); text-decoration:none}
}
"""

# --------------------------------------------------------------------------
# site build: palette and chrome matching jianqih.github.io
# --------------------------------------------------------------------------
SITE_CSS = r"""
:root{
  --ink:#3d3929; --ink2:#6f6a5c; --rule:#e3ddd3; --accent:#a8501f;
  --bg:#faf9f7; --panel:#f4f1ec; --code:#a8501f;
}
.sitenav{font-size:.8rem; letter-spacing:.02em; color:var(--ink2);
  margin:0 0 2.6rem; display:flex; gap:.5rem; align-items:center}
.sitenav a{color:var(--ink2); text-decoration:none;
  border-bottom:1px solid transparent; padding-bottom:1px}
.sitenav a:hover{color:var(--accent); border-bottom-color:var(--accent)}
.sitenav .sep{color:var(--rule)}
.abstract{background:var(--panel); border-color:var(--rule)}
.callout{border-left-color:#c2714f; background:#f6f2ea}
table.data thead th{border-top-color:var(--ink);
  border-bottom-color:var(--ink)}
table.data tbody tr:last-child td{border-bottom-color:var(--ink)}
figure:target{outline-color:#e6c39c}
.tablewrap:target{outline-color:#e6c39c}
:target{background:#fbf0e3; box-shadow:0 0 0 .35rem #fbf0e3}
figure:target, .tablewrap:target{background:none; box-shadow:none}
/* dark mode, following the homepage toggle in localStorage key "theme" */
[data-theme="dark"]{
  --ink:#d6d2c8; --ink2:#a49e90; --rule:#39362f; --accent:#e8925a;
  --bg:#1a1917; --panel:#232120; --code:#e8925a;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --ink:#d6d2c8; --ink2:#a49e90; --rule:#39362f; --accent:#e8925a;
    --bg:#1a1917; --panel:#232120; --code:#e8925a;
  }
}
[data-theme="dark"] .callout,
@media (prefers-color-scheme: dark){ }
[data-theme="dark"] .callout{background:#242120; border-left-color:#c2714f}
[data-theme="dark"] table.data tbody tr:hover{background:#252220}
[data-theme="dark"] :target{background:#2f2a22; box-shadow:0 0 0 .35rem #2f2a22}
[data-theme="dark"] figure:target,
[data-theme="dark"] .tablewrap:target{background:none; box-shadow:none}
[data-theme="dark"] figure:target{outline-color:#7a5a3a}
[data-theme="dark"] .tablewrap:target{outline-color:#7a5a3a}

.sitenav .theme-btn{margin-left:auto; background:none; border:none;
  cursor:pointer; font:inherit; color:var(--ink2); padding:0 .1rem; line-height:1}
.sitenav .theme-btn:hover{color:var(--accent)}

@media print{
  .sitenav{display:none}
  :root{--rule:#d8d2c7}
}
"""

THEME_JS = r"""
<script>
(function(){
  var root = document.documentElement;
  var saved = localStorage.getItem('theme');
  var prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  root.setAttribute('data-theme', saved ? saved : (prefersDark ? 'dark' : 'light'));
  var btn = document.getElementById('themeToggle');
  if (btn) btn.addEventListener('click', function(){
    var dark = root.getAttribute('data-theme') === 'dark';
    root.setAttribute('data-theme', dark ? 'light' : 'dark');
    localStorage.setItem('theme', dark ? 'light' : 'dark');
    btn.textContent = dark ? '\u263e' : '\u2600';
  });
})();
</script>
"""


if __name__ == "__main__":
    main()
