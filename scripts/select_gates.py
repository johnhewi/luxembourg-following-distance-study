#!/usr/bin/env python3
"""Fix two diagnostic edges using route demand before running the experiment."""
import json
from collections import Counter, defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/lust"


def count_continued_traversals():
    counts = Counter()
    files = sorted((DATA / "DUERoutes").glob("local.static.*.rou.xml"))
    if len(files) != 3:
        raise ValueError("Fetch the three LuST local route files before selecting gates.")
    for path in [*files, DATA / "transit.rou.xml"]:
        for _, vehicle in ET.iterparse(path, events=["end"]):
            if vehicle.tag != "vehicle":
                continue
            departure = float(vehicle.attrib["depart"])
            if 28800 <= departure < 32400:
                route = vehicle.find("route").attrib["edges"].split()
                counts.update(route[:-1])
            vehicle.clear()
    return counts


def main():
    net = ET.parse(DATA / "lust.net.xml").getroot()
    edges = {edge.attrib["id"]: edge for edge in net.findall("edge")
             if edge.get("function") != "internal"}
    incoming = defaultdict(set)
    signal_sources = set()
    for conn in net.findall("connection"):
        src, dest = conn.attrib["from"], conn.attrib["to"]
        if src in edges and dest in edges:
            incoming[dest].add(src)
            if conn.get("tl"):
                signal_sources.add(src)
    merges = {eid for eid, sources in incoming.items()
              if edges[eid].get("type") == "highway.motorway" and
              {"highway.motorway", "highway.motorway_link"} <=
              {edges[src].get("type") for src in sources}}
    counts = count_continued_traversals()
    selections = {}
    for label, pool in [("motorway_merge", merges), ("signal_approach", signal_sources)]:
        selected = min(pool, key=lambda eid: (-counts[eid], eid))
        selections[label] = selected
        edge = edges[selected]
        lanes = edge.findall("lane")
        print(f"{label}: {selected}, {counts[selected]} scheduled through traversals, "
              f"{len(pool)} candidates, {len(lanes)} lanes, "
              f"{lanes[0].get('length')} m, junctions {edge.get('from')} to {edge.get('to')}, "
              f"downstream xy {lanes[0].get('shape').split()[-1]} m")
    output = ROOT / "config/gates.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(selections, indent=2) + "\n")


if __name__ == "__main__":
    main()
