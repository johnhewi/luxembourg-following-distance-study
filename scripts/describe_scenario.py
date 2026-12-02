#!/usr/bin/env python3
"""Audit the modeled road network and the unmodified 24-hour trip schedule."""
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

DATA = Path(__file__).resolve().parents[1] / "data" / "lust"

def describe_network():
    root = ET.parse(DATA / "lust.net.xml").getroot()
    edges = {e.get("id"): e for e in root.findall("edge") if e.get("function") != "internal"}
    lanes = [lane for e in edges.values() for lane in e.findall("lane")]
    types = Counter(e.get("type") for e in edges.values())
    connections = {(c.get("from"), c.get("to")) for c in root.findall("connection")
                   if c.get("from") in edges and c.get("to") in edges}
    transitions = Counter((edges[a].get("type"), edges[b].get("type")) for a,b in connections)
    print("External directed edges", len(edges))
    print("Directed edge-km (lane 0)", round(sum(float(e.find("lane").get("length")) for e in edges.values()) / 1000, 3))
    print("External lane-km", round(sum(float(lane.get("length")) for lane in lanes) / 1000, 3))
    print("Distinct traffic light controllers", len({e.get("id") for e in root.findall("tlLogic")}))
    print("Motorway and motorway-link edges", types["highway.motorway"], types["highway.motorway_link"])
    print("Ramp-to-motorway connections", transitions["highway.motorway_link","highway.motorway"])
    print("Motorway-to-ramp connections", transitions["highway.motorway","highway.motorway_link"])
    print("Bus stops", len(ET.parse(DATA / "busstops.add.xml").findall("busStop")))

def describe_demand():
    files = [*sorted((DATA / "DUERoutes").glob("local.static.*.rou.xml")), DATA / "transit.rou.xml", DATA / "buslines.rou.xml"]
    counts = Counter()
    for path in files:
        for _, vehicle in ET.iterparse(path):
            if vehicle.tag == "vehicle":
                hour = int(float(vehicle.get("depart")) // 3600)
                counts[hour, path.name == "buslines.rou.xml"] += 1
                vehicle.clear()
    print("hour  private  buses  total")
    for hour in range(24):
        private, buses = counts[hour,False], counts[hour,True]
        print(f"{hour:02d}  {private:7d}  {buses:5d}  {private+buses:5d}")

if __name__ == "__main__":
    describe_network()
    describe_demand()
