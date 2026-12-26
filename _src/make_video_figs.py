# -*- coding: utf-8 -*-
"""Regenerate the three data-driven inset figures used by the 90 s film."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIGS = HERE / "v8" / "figs"
FIGS.mkdir(parents=True, exist_ok=True)
VD = json.loads((HERE / "video_data_90.json").read_text(encoding="utf-8"))
ORDER = ["sg_60", "sg_90", "sg_120", "sz_60", "sz_90", "sz_120",
         "sh_60", "sh_90", "sh_120"]
NAME = {c: c.split("_")[0].upper() + c.split("_")[1] for c in ORDER}
COL = {"sg": "#1f6f8b", "sz": "#b5532a", "sh": "#5b4b8a"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "figure.facecolor": "white", "axes.facecolor": "white"})


def fig_gap():
    rows = sorted(VD["certificate"], key=lambda r: ORDER.index(r["cell"]))
    gaps = [r["gap_pct"] for r in rows]
    x = list(range(len(rows)))
    fig, ax = plt.subplots(figsize=(10.4, 6.4), dpi=180)
    bars = ax.bar(x, gaps, color=[COL[r["cell"].split("_")[0]] for r in rows],
                  width=0.66)
    for b, g in zip(bars, gaps):
        ax.text(b.get_x() + b.get_width() / 2, g + 0.12, f"{g:.2f}%",
                ha="center", va="bottom", fontsize=13, color="#24323d")
    mean = sum(gaps) / len(gaps)
    ax.axhline(mean, color="#c0392b", lw=1.8, ls="--")
    ax.text(-0.42, mean + 0.18, f"mean {mean:.2f}%",
            ha="left", va="bottom", color="#c0392b", fontsize=14, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([NAME[r["cell"]] for r in rows])
    ax.set_ylabel("open-interval gap (%)")
    ax.set_ylim(0, max(gaps) + 1.2)
    ax.grid(axis="y", alpha=0.22)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIGS / "fig3_gap.png", bbox_inches="tight")
    plt.close(fig)


def fig_fleet():
    l2, l3 = VD["L2"], VD["L3"]
    fig, ax = plt.subplots(figsize=(9.6, 6.4), dpi=180)
    names = ["2D plan\nreplayed in 3D", "re-sequenced\nin 3D"]
    hover = [l2["hover_kJ"], l3["hover_kJ"]]
    flight = [l2["flight_kJ"], l3["flight_kJ"]]
    x = [0, 1]
    b1 = ax.bar(x, hover, width=0.52, color="#d9a15b", label="hover")
    b2 = ax.bar(x, flight, width=0.52, bottom=hover, color="#1f6f8b", label="flight")
    for i in x:
        ax.text(i, hover[i] + flight[i] + 3.5,
                f"{l2['energy_kJ'] if i == 0 else l3['energy_kJ']:.1f} kJ",
                ha="center", va="bottom", fontsize=16, fontweight="bold")
        ax.text(i, hover[i] / 2, f"{hover[i]:.1f}", ha="center", va="center",
                color="#4a2c0a", fontsize=12)
        ax.text(i, hover[i] + flight[i] / 2, f"{flight[i]:.1f}", ha="center",
                va="center", color="white", fontsize=12)
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylabel("sortie energy (kJ)")
    ax.set_ylim(0, max(hover[i] + flight[i] for i in x) * 1.22)
    ax.legend(frameon=False, loc="upper right", fontsize=12)
    ax.grid(axis="y", alpha=0.22)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIGS / "fig6_energy.png", bbox_inches="tight")
    plt.close(fig)


def fig_profile():
    pts = VD["L3"]["points"]
    s = [p["s"] for p in pts]
    z = [p["z"] for p in pts]
    fig, ax = plt.subplots(figsize=(10.4, 6.2), dpi=180)
    ax.fill_between(s, 0, z, color="#1f6f8b", alpha=0.13)
    ax.plot(s, z, color="#1f6f8b", lw=2.4)
    imax = max(range(len(z)), key=lambda i: z[i])
    ax.scatter([s[imax]], [z[imax]], color="#c0392b", zorder=5, s=34)
    ax.annotate(f"peak altitude {z[imax]:.0f} m",
                xy=(s[imax], z[imax]), xytext=(s[imax] + 0.18 * max(s), z[imax] - 8),
                arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.4),
                color="#c0392b", fontsize=13)
    ax.set_xlabel("horizontal distance along the re-sequenced sortie (m)")
    ax.set_ylabel("altitude (m)")
    ax.set_ylim(0, max(z) * 1.12)
    ax.grid(alpha=0.22)
    fig.tight_layout()
    fig.savefig(FIGS / "fig7c.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_gap()
    fig_fleet()
    fig_profile()
    print("wrote", FIGS / "fig3_gap.png", FIGS / "fig6_energy.png", FIGS / "fig7c.png")
