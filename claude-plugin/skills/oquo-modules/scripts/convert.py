#!/usr/bin/env python3
"""Converts or merges OQUO modules between Turtle and RDF/XML without breaking infinite values.

When rdflib reads "INF"^^xsd:double it writes it back as "inf", which HermiT rejects as an
invalid xsd:double. This script restores them as "INF" and "-INF", as the published modules
write them (for example, in the last interval of a conversion with no upper bound).

Usage:
    python3 convert.py INPUT [INPUT...] -o OUTPUT.owl     # RDF/XML (what Protégé saves)
    python3 convert.py INPUT [INPUT...] -o OUTPUT.ttl     # Turtle

With several inputs, it merges them (for example, the module and its generated conversions).
Only one owl:Ontology is kept: the one of the first input.
"""
import argparse
import math

from rdflib import Graph, Literal
from rdflib.namespace import OWL, RDF, XSD


def fix_infinities(g):
    for s, p, o in list(g):
        if isinstance(o, Literal) and o.datatype in (XSD.double, XSD.float):
            v = o.toPython()
            if isinstance(v, float) and (math.isinf(v) or math.isnan(v)):
                txt = "NaN" if math.isnan(v) else ("INF" if v > 0 else "-INF")
                g.remove((s, p, o))
                g.add((s, p, Literal(txt, datatype=o.datatype, normalize=False)))
    return g


def load(f):
    g = Graph()
    if f.endswith((".ttl", ".n3")):
        g.parse(f, format="turtle")
    else:
        try:
            g.parse(f, format="xml")
        except Exception:
            g.parse(f)
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    g = Graph()
    main_onts = None
    for i, f in enumerate(args.inputs):
        h = load(f)
        onts = set(h.subjects(RDF.type, OWL.Ontology))
        if i == 0:
            main_onts = onts
        else:
            for o in onts - (main_onts or set()):
                for t in list(h.triples((o, None, None))):
                    h.remove(t)
        for p, n in h.namespaces():
            g.bind(p, n, override=False)
        for t in h:
            g.add(t)
    fix_infinities(g)
    g.serialize(args.out, format="turtle" if args.out.endswith(".ttl") else "pretty-xml")
    print(f"{len(g)} triples in {args.out}")


if __name__ == "__main__":
    main()
