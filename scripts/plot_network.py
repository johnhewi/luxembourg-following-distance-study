#!/usr/bin/env python3
"""Render the full LuST road network and the two prespecified flow counters."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]


def hierarchy(edge):
    road_type = edge.get("type", "")
    if "motorway" in road_type:
        return "Motorway or ramp"
    if "primary" in road_type or "secondary" in road_type:
        return "Primary or secondary"
    return "Other road"


def main():
    net = ET.parse(ROOT / "data/lust/lust.net.xml")
    gates = json.loads((ROOT / "config/gates.json").read_text())
    styles = {"Other road": ("#c0c7ca", 0.29),
              "Primary or secondary": ("#718492", 0.60),
              "Motorway or ramp": ("#263f56", 1.1)}
    lines = {key: [] for key in styles}
    locations = {}
    for edge in net.findall("edge"):
        if edge.get("function") == "internal":
            continue
        lane = edge.find("lane")
        shape = [tuple(map(float, xy.split(",")[:2])) for xy in lane.get("shape").split()]
        lines[hierarchy(edge)].append(shape)
        if edge.get("id") in gates.values():
            locations[edge.get("id")] = shape[-1]

    fig = plt.figure(figsize=(6.30, 3.95), facecolor="white")
    ax = fig.add_axes([0.01, 0.015, 0.98, 0.98])
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_xlim(-420, 20450)
    ax.set_ylim(-450, 11800)
    for name, (color, width) in styles.items():
        ax.add_collection(LineCollection(lines[name], colors=color, linewidths=width,
                                         capstyle="round", zorder=1))

    marks = [("signal_approach", "Signal approach", "2 approach lanes", "#a34e22", "s", 7850),
             ("motorway_merge", "Motorway merge", "4 downstream lanes", "#136b65", "o", 4870)]
    for key, label, note, color, marker, target_y in marks:
        x, y = locations[gates[key]]
        ax.plot([x, 14520], [y, target_y], color="white", linewidth=2.4, zorder=2)
        ax.plot([x, 14520], [y, target_y], color=color, linewidth=0.85, zorder=3)
        ax.plot(x, y, marker, color=color, markersize=5.8, markeredgecolor="white",
                markeredgewidth=0.8, zorder=4)
        ax.text(14760, target_y, label, fontsize=9.4, color=color, weight="bold",
                va="center")
        ax.text(14760, target_y - 620, note, fontsize=7.6, color="#34434b", va="center")

    handles = [Line2D([], [], color=color, lw=max(width, 1.0), label=name)
               for name, (color, width) in reversed(list(styles.items()))]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(14140, 540),
              bbox_transform=ax.transData, frameon=False, fontsize=7.4,
              handlelength=2.1, labelspacing=0.52, borderaxespad=0)
    ax.annotate("N", xy=(950, 10180), xytext=(950, 8900), ha="center", va="center",
                fontsize=8, weight="bold", color="#34434b",
                arrowprops=dict(arrowstyle="-|>", color="#34434b", lw=0.7))
    ax.plot([520, 2520], [220, 220], color="#263f56", lw=1.4)
    ax.text(1520, 500, "2 km", fontsize=7.5, ha="center", color="#263f56")
    output = ROOT / "paper/network.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.015)
    plt.close(fig)


if __name__ == "__main__":
    main()
