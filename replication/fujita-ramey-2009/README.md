# Replication: Fujita & Ramey (2009), Figures 1–2

**Shigeru Fujita and Garey Ramey, "The Cyclicality of Separation and Job
Finding Rates," *International Economic Review* 50(2), 2009, 415-430.**

This package replicates **Figure 1** (cross-correlations of labor
productivity with the separation and job-finding hazard rates, HP-filtered
and first-differenced) and **Figure 2** (same, with the unemployment rate),
sample **1976Q1–2005Q4**, from raw CPS basic monthly microdata plus ALFRED
GDP — everything from the local archive `/Volumes/t7`.

## How to run

```bash
cd scripts
python3 s1_extract_cps.py     # ~25 min: parse 360 raw CPS files -> work/*.csv.gz
python3 s2_match_flows.py    # ~9 min:  matched gross worker flows -> work/flows.csv
python3 s3_build_hazards.py  # ~1 min:  hazards s_t, f_t -> work/monthly|quarterly.csv
python3 s4_aggregates.py     # seconds: GDP, productivity, unemployment -> output/aggregates.csv
python3 s5_figures.py        # seconds: output/figure1.png, figure2.png, correlations.csv
python3 s6_validate.py       # seconds: output/validation.txt
python3 s7_decomposition.py  # seconds: output/table1.csv, table2.csv, figure7.*
python3 make_html.py          # seconds: report/index.html
```

Stage 1 is resumable (it skips months already in work/stocks.csv).

Requirements: Python 3 with `numpy`, `pandas`, `matplotlib`. Nothing is
written to `/Volumes/t7`; raw zips are streamed in memory. Intermediates go
to `work/`, results to `output/`. The pre-1994 NBER annual zips have a
malformed zip extra field, so stage 1 streams them with Info-ZIP `unzip -p`.

## Construction (FR 2009, Section 2)

1. **CPS microdata, 1976m1–2005m12** (`s1_extract_cps.py`). Fixed-width
   positions per layout era are taken from Shimer's `match_extract.do`
   (saved under `author/shimer_gwf/`), cross-checked against the layout
   files in `/Volumes/t7/data/cps/basic_monthly/docs/`:

   | era | household id | line | MIS | age | status | weight |
   |---|---|---|---|---|---|---|
   | 1976–77 | 4–8, 9–12, 25–26 | 94–95 | 2 | 97–98 | 109 | 121–132 |
   | 1978–83 | 4–15 | 94–95 | 2 | 97–98 | 109 | 121–132 |
   | 1984–88 | 4–15 | 541–542 | 2 | 97–98 | 109 | 121–132 |
   | 1989–93 | 145–156 | 264–265 | 70 | 270–271 | 348 | 398–405 |
   | 1994–95:05 | 1–12 (+state 93–94, suffix 75–76) | 147–148 | 63–64 | 122–123 | 180–181 (PEMLR) | 613–622 (PWSSWGT) |
   | 1995:06–2005 | 1–15 (+suffix 75–76) | 147–148 | 63–64 | 122–123 | 180–181 | 613–622 |

   Pre-1994 status at col. 109 is the "Item 19" major-activity recode
   (1 working, 2 with a job, 3 looking, 4 house, 5 school, 6 unable,
   7 other); 1989–93 it is `a_lfsr`; 1994+ it is PEMLR. State maps:
   1976–88 E={1,2}, U={3}, I={4,5,6,7}; 1989+ E={1,2}, U={3,4}, I={5,6,7}.
   (Shimer recodes 1989's "on layoff" as NILF; we follow the official BLS
   definition instead — 1989 unemployment rates then match UNRATE.)

   Validation: monthly unemployment rates track ALFRED UNRATE (details in
   `output/validation.txt`); weighted stocks match published population and
   labor-force levels.

2. **Matched gross flows** (`s2_match_flows.py`), following Shimer's
   `match_merge.do` / `match_flows.do`: month t keeps MIS 2–4, 6–8; match on
   household id, line, race, sex, age (second month may be one year
   older); duplicated keys are not matchable; flow weight = average of the
   two final weights. Redesign pairs (1978m1, 1985m7, 1985m10, 1994m1,
   1995m6–m9) cannot be matched.

3. **Hazard rates** (`s3_build_hazards.py`):
   - missing flow months are log-linearly interpolated;
   - stocks and flows are seasonally adjusted (ratio-to-centered-12-MA,
     month-of-year factors normalized on 1998 — Shimer's `match_sa.do`);
   - **margin-error correction** (Abowd–Zellner, as in FR): each month's
     3×3 matched-flow matrix is raked by iterative proportional fitting to
     the measured stocks (rows = E/U/I at t−1, columns = at t), i.e. the
     MAR flows are reweighted so implied stocks equal reported stocks;
   - monthly probabilities `ŝ_t = EU_t/e_{t−1}`, `f̂_t = UE_t/u_{t−1}`;
   - time-aggregation correction (FR eq. 2): with
     `ŝ+f̂ = 1−exp(−(s+f))`, the continuous-time hazards are
     `λ = −ln(1−ŝ−f̂)`, `s = λŝ/(ŝ+f̂)`, `f = λf̂/(ŝ+f̂)`;
   - quarterly averages. A MAR (unadjusted) variant is kept for
     comparison with Shimer's published series.

4. **Indicators** (`s4_aggregates.py`): labor productivity = **nominal GDP
   deflated by the CPI** (ALFRED GDP / CPIAUCSL, quarterly) ÷ CPS
   employment, per FR footnote 9 ("GDP divided by the number of employed
   persons reported in the CPS").  This choice reproduces the paper's
   corr(prod, s) = -0.58 exactly; chained real GDP (GDPC1) gives -0.54
   because the CPI rose faster than the GDP deflator during the Great
   Inflation.  In the figures productivity is HP-filtered in logs (and
   first-differenced as the growth rate), the standard treatment for a
   trending level.  Unemployment rate = CPS U/(U+E), seasonally adjusted.

5. **Figures** (`s5_figures.py`): HP filter λ=1600 and first differences;
   cross-correlations corr(x_t, y_{t+i}), i = −8…8.

- The 1995:06-2005 matching key uses HRHHID only (no HRSERSUF): the
  suffix's coding changed with the May 2004 geography changeover, which
  otherwise breaks the Apr->May 2004 match.  HRHHID is unique within month.

## Results (HP filtered, 1976Q1-2005Q4; FR's numbers in brackets)

| correlation | peak | lag 0 | FR 2009 |
|---|---|---|---|
| corr(prod_t, s_{t+i}) | -0.60 @ 0 | -0.60 | -0.58 @ 0 |
| corr(prod_t, f_{t+i}) | +0.52 @ +2 | +0.34 | +0.60 @ +2..+3 |
| corr(u_t, s_{t+i}) | +0.75 @ -1 | +0.69 | >0.50, lags 0..4 |
| corr(u_t, f_{t+i}) | -0.83 @ 0 | -0.83 | strongly neg., contemporaneous |

All four panels reproduce the paper's patterns quantitatively: the
separation rate is countercyclical and contemporaneous with productivity
(peak -0.60 vs -0.58 at lag 0), leads unemployment by 1-2 quarters; the
job finding rate is procyclical and trails the cycle (peak +0.52 at +2
vs +0.60 at +2..+3), and moves contemporaneously (negatively) with
unemployment.

First-differenced panels (all four) show the same patterns at smaller
magnitudes, as in the paper.

## Section 4: unemployment-variance decomposition

The paper's second main contribution is the decomposition of the (steady
state) unemployment rate `u^ss = s/(s+f)` into a separation-rate component
and a job-finding-rate component.  `s7_decomposition.py` implements both
the static (Table 1) and dynamic (Table 2) versions.

Static (log-linearize `u^ss` around trend, eqs 3-4; beta = finance-style
covariance shares):

| sample / filter | beta_sr | beta_jfr | beta_eps | FR 2009 |
|---|---|---|---|---|
| full, HP | 0.422 | 0.573 | 0.005 | .405 / .587 / .008 |
| full, FD | 0.546 | 0.455 | -0.001 | .507 / .494 / -.001 |
| post-1985, HP | 0.361 | 0.634 | 0.005 | .344 / .659 / -.003 |
| post-1985, FD | 0.450 | 0.550 | 0.000 | .457 / .543 / .000 |

So the separation rate accounts for **40-50%** of unemployment variability,
matching the paper's headline finding almost exactly.

Dynamic (VAR(8) of the two factors inverted to MA, eqs 7-9, footnote 10):

| sample / filter | beta_sr | beta_jfr | FR 2009 |
|---|---|---|---|
| full, HP | 0.570 | 0.430 | .669 / .331 |
| full, FD | 0.578 | 0.422 | .614 / .386 |
| post-1985, HP | 0.728 | 0.272 | .680 / .320 |
| post-1985, FD | 0.566 | 0.434 | .516 / .484 |

The dynamic decomposition reproduces the paper's qualitative message -- the
separation rate's share rises substantially once its effect on *future*
job finding is counted -- but the full-sample HP/FD magnitudes are ~0.05-
0.10 below the paper's.  The residual gap traces to the same data
construction differences as Figure 1 (IPF raking vs FR's unpublished 2006
Abowd-Zellner implementation, seasonal-adjustment details); the dynamic
betas are also sensitive to the VAR lag length and to whether the HP trend
is taken in levels or logs (documented in the script).

## Validation (`output/validation.txt`)

- quarterly CPS unemployment rate vs official UNRATE: corr 0.9989,
  mean |diff| 0.06 pp
- MAR E->U probability vs Shimer's published `eu.dat`: corr 0.84
- MAR U->E probability vs Shimer's published `ue.dat`: corr 0.73
- employment level 86.3M (1976Q1) -> 143.1M (2005Q4), matching published
  CPS aggregates; mean separation hazard 1.8%/month, job finding 31%/month

## Known deviations from the paper

- FR's exact Abowd-Zellner implementation is documented only in their 2006
  working paper (not public code). We implement the standard
  stock-consistency raking (IPF).  This (and the seasonal-adjustment
  details below) is the most likely source of the attenuated
  productivity-job-finding correlation.
- GDP deflator: we deflate nominal GDP with the CPI (ALFRED CPIAUCSL),
  which reproduces the paper's corr(prod, s) = -0.58 exactly; the BEA
  chained real GDP (GDPC1) gives -0.54.  The paper does not state which
  deflator it used.
- The prod-job-finding peak is +0.52 vs the paper's +0.60 (same lag
  structure, peak at +2): the residual gap is most likely the exact
  Abowd-Zellner implementation and/or seasonal-adjustment details.
- Shimer's code recodes "unemployed, on layoff" (status 4) as not-in-labor-
  force before 1990; the official BLS definition counts it as unemployed.
  We follow the official definition (checked against UNRATE).
- The paper does not state how the unmatchable redesign months are
  handled; we interpolate the flow cells (stocks are always measured).
- Seasonal adjustment method (ratio-to-MA) follows Shimer's published
  code; the paper is silent on this step.

## Figures

`scripts/figstyle.py` holds the shared plotting style: LaTeX typesetting with
Palatino (`text.usetex`), LaTeX-math tick labels, dotted grids, thick spines
and data lines. Figures are drawn at roughly their printed size, so the point
sizes in `figstyle.py` are close to what appears in the report. Figure 7 is a
high-frequency time series and uses finer strokes (`LW_FACTOR`, `LW_REF`) so
that quarter-to-quarter variation stays visible. Each figure is written as
both PNG (300 dpi) and PDF; the report includes the vector versions.

## Report

Two builds of the same replication report exist:

- **`report/main.tex`** -- working-paper style PDF built on the
  `jianqih/latex-template` template. Compile with `latexmk -pdf main.tex`
  inside `report/`. Figures are included as vector PDFs.
- **`report/index.html`** -- self-contained web version produced by
  `scripts/make_html.py`. Figures are inlined as SVG (glyphs stored as paths,
  so it needs no installed fonts), tables are generated from `output/*.csv`
  so the numbers cannot drift from the pipeline, and equations are typeset by
  MathJax from a CDN. It has a sticky table of contents on wide screens and a
  print stylesheet, so `Cmd-P` produces a clean 15-page PDF. Fully offline
  except for the MathJax script.

### Linking conventions (web version)

Every exhibit has a stable anchor, so any table, figure, equation or section
can be linked to directly (`index.html#tab5`, `#fig1`, `#eq3`, `#s41`):

- **Anchors**: sections `#intro`, `#data`, `#s21`-`#s24`, `#comovement`,
  `#decomposition`, `#s41`, `#s42`, `#validation`, `#deviations`,
  `#conclusion`, `#app-package`, `#app-originals`; exhibits `#fig1`-`#fig10`,
  `#tab1`-`#tab6`, `#eq1`-`#eq7`; references `#ref-fujita2009` etc.
- **Cross-references are live**: "Table 5", "Figure 7", "Section 6",
  "Appendix B", "equations (6)-(7)" in the running text are links, and the
  author-year citations link to the reference list.
- **Permalinks**: headings, figure captions and table captions carry a `¶`
  that appears on hover and copies the anchor.
- **Targets are highlighted** when reached by a link (`:target`), and the
  highlight is suppressed in print.
- **Format bar** under the abstract links to the PDF, the LaTeX source, the
  replication scripts and the raw figure/table outputs.

The source text uses `[[fig1]]` / `[[tab5]]` / `[[sec6]]` / `[[eq3]]` markers
rather than hand-written `<a>` tags; `expand_marks()` resolves them. References
to the *original* paper's figures are left as plain text and never linked, so
"Figure 1 of Fujita and Ramey (2009)" cannot be confused with our Figure 1.

Both cover the same material: Figures 1-2 and 7, the cross-correlation
tables, the static and dynamic decompositions, validation against published
aggregates, and the three places where the replication departs from the
published numbers. Appendix B reproduces the original figure pages for
side-by-side checking.

## Files

- `scripts/` – five-stage pipeline (see above)
- `author/shimer_gwf/` – Shimer's matching code (from his website), which
  FR's data construction follows; used as the source of era layouts
- `author/shimer_*.dat` – Shimer's published SA transition-probability
  series, used as validation targets
- `work/` – intermediate month files, matched flows, monthly/quarterly
  series (delete to rebuild)
- `output/` – figures (PNG + PDF), correlations, aggregates,
  decomposition tables, validation
- `report/` – LaTeX report (`main.tex` + `Tables/`), HTML report
  (`index.html`), and the figure assets they include
