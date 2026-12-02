"""
Shared matplotlib style for the replication figures.

Figures are drawn at approximately their printed size, so the point sizes set
here are close to what the reader sees in ``report/main.pdf``.  All text is
typeset by LaTeX with Palatino, matching the body of the report.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, MultipleLocator  # noqa: E402

LATEX_PREAMBLE = r"\usepackage{mathpazo}"

# point sizes (see module docstring)
FS_BASE = 10.0
FS_TITLE = 10.0
FS_TICK = 9.3
FS_LABEL = 10.0
FS_LEGEND = 9.0

LW_DATA = 2.0          # data lines
LW_ZERO_H = 0.9        # horizontal zero line
LW_ZERO_V = 1.5        # vertical zero line
LW_AXES = 1.0          # spines


def apply():
    """Install the shared rcParams.  Call once before building figures."""
    plt.rcParams.update({
        "text.usetex": True,
        "text.latex.preamble": LATEX_PREAMBLE,
        "font.family": "serif",
        "font.serif": ["Palatino", "Times", "DejaVu Serif"],
        "font.size": FS_BASE,
        "axes.titlesize": FS_TITLE,
        "axes.labelsize": FS_LABEL,
        "xtick.labelsize": FS_TICK,
        "ytick.labelsize": FS_TICK,
        "legend.fontsize": FS_LEGEND,
        "axes.linewidth": LW_AXES,
        "lines.linewidth": LW_DATA,
        "lines.solid_capstyle": "round",
        "lines.solid_joinstyle": "round",
        "xtick.major.width": LW_AXES,
        "ytick.major.width": LW_AXES,
        "xtick.major.size": 4.0,
        "ytick.major.size": 4.0,
        "xtick.minor.width": 0.9,
        "ytick.minor.width": 0.9,
        "xtick.direction": "out",
        "ytick.direction": "out",
        "grid.linewidth": 0.55,
        "figure.dpi": 200,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.03,
        # glyphs become paths so the SVG needs no fonts installed
        "svg.fonttype": "path",
    })


def save(fig, stem, dpi=300):
    """Write PNG (raster), PDF (LaTeX) and SVG (HTML) versions."""
    fig.savefig(stem + ".png", dpi=dpi)
    fig.savefig(stem + ".pdf")
    fig.savefig(stem + ".svg")
    plt.close(fig)


def mathtext_fmt(digits=1, drop_trailing_zeros=True):
    """Tick label formatter producing LaTeX math, e.g. $-0.8$, $0$, $1$."""
    def fmt(v, pos=None):                       # noqa: ARG001
        if abs(v) < 1e-9:
            return r"$0$"
        s = f"{v:.{digits}f}"
        if drop_trailing_zeros and "." in s:
            s = s.rstrip("0").rstrip(".")
        if s in ("-0", ""):
            return r"$0$"
        return f"${s}$"
    return FuncFormatter(fmt)


def style_axes(ax, ylim=None, ystep=0.2, xstep=2, xlab=r"$i=$",
               grid=True, ydigits=1, xdigits=0):
    """Common panel styling: LaTeX ticks, dotted grid, box spines."""
    for spine in ax.spines.values():
        spine.set_linewidth(LW_AXES)
    ax.tick_params(width=LW_AXES, length=4.0, pad=2.5)
    if ylim is not None:
        ax.set_ylim(*ylim)
    if ystep:
        ax.yaxis.set_major_locator(MultipleLocator(ystep))
    ax.yaxis.set_major_formatter(mathtext_fmt(ydigits))
    ax.xaxis.set_major_formatter(mathtext_fmt(xdigits))
    if xstep:
        ax.xaxis.set_major_locator(MultipleLocator(xstep))
    if grid:
        ax.grid(True, which="major", ls=":", lw=0.55, color="0.45")
        ax.set_axisbelow(True)
    if xlab is not None:
        ax.set_xlabel(xlab, labelpad=1.5)
