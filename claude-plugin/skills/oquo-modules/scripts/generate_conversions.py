#!/usr/bin/env python3
"""Generates OQUO scale conversions from a table of thresholds (TSV).

Each row of the TSV is a point mapping. Columns (with a header row):

    input_scale      input          output
    p:FooMetricScale [0, 0.1)       model:Level1           # cardinal -> ordinal or nominal
    p:FooMetricScale [0.1, INF)     model:Level2
    p:BarMetricScale [0, 1]         100*x+0                # cardinal -> cardinal (slope*x+intercept)
    p:BazMetricScale p:BazLevel3    50                     # ordinal or nominal -> cardinal
    p:QuxMetricScale p:QuxLevelA    model:Level2           # ordinal or nominal -> ordinal or nominal

The rows of the same input scale make up one conversion to the output scale
(--output-scale). The types of the scales (cardinal, ordinal or nominal) are read from the
graphs passed with --graphs (the core, the quality model and the framework module), as are
their bounds, categories and labels. The script checks coverage (the whole range of a
cardinal scale, with no gaps or overlaps, or all of its categories) and writes the
conversions, mappings and intervals in Turtle, ready to be added to the module.

Usage:
    python3 generate_conversions.py thresholds.tsv --output-scale model:PercentageScale \
        --graphs oquo-core.owl model-qm.owl module.ttl -o conversions.ttl \
        [--prefix p=https://purl.org/NAME#] [--force]

Without --force, any coverage or type error stops the script without writing anything.
"""
import argparse
import csv
import math
import re
import sys

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

OQUO = Namespace("https://purl.org/oquo#")
QM = Namespace("http://purl.org/net/QualityModel#")
OM = Namespace("http://www.wurvoc.org/vocabularies/om-1.8/")

CARDINAL = {OM.Ratio_scale, OM.Interval_scale, OM.Cardinal_scale}
ORDINAL = {OM.Ordinal_scale}
NOMINAL = {OM.Nominal_scale}
CLASSES = {
    ("cardinal", "cardinal"): "CardinalToCardinal", ("cardinal", "ordinal"): "CardinalToOrdinal",
    ("cardinal", "nominal"): "CardinalToNominal", ("ordinal", "cardinal"): "OrdinalToCardinal",
    ("ordinal", "ordinal"): "OrdinalToOrdinal", ("ordinal", "nominal"): "OrdinalToNominal",
    ("nominal", "cardinal"): "NominalToCardinal", ("nominal", "ordinal"): "NominalToOrdinal",
    ("nominal", "nominal"): "NominalToNominal",
}
INTERVAL = re.compile(r"^\s*([\[(])\s*([^,]+?)\s*,\s*([^\])]+?)\s*([\])])\s*$")
LINEAR = re.compile(r"^\s*([-+0-9.eE]+)\s*\*\s*x\s*([-+]\s*[0-9.eE]+)?\s*$")


class Error(Exception):
    pass


def number(text):
    t = text.strip().upper()
    if t in ("INF", "+INF", "INFINITY", "∞"):
        return math.inf
    if t in ("-INF", "-INFINITY", "-∞"):
        return -math.inf
    return float(t)


def fmt(x):
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    return repr(float(x))


def lit_double(x):
    if math.isinf(x):
        return Literal("INF" if x > 0 else "-INF", datatype=XSD.double, normalize=False)
    return Literal(float(x), datatype=XSD.double)


def local(iri):
    return re.split(r"[#/]", str(iri))[-1]


def namespace_of(iri):
    s = str(iri)
    return s[: s.rfind("#") + 1] if "#" in s else s[: s.rfind("/") + 1]


class Context:
    def __init__(self, graphs, prefixes):
        self.g = Graph()
        for f in graphs:
            if f.endswith((".ttl", ".n3")):
                self.g.parse(f, format="turtle")
            else:
                try:
                    self.g.parse(f, format="xml")
                except Exception:
                    self.g.parse(f)
        self.ns = {p: str(n) for p, n in self.g.namespaces()}
        self.ns.update(prefixes)

    def iri(self, curie):
        c = curie.strip()
        if c.startswith("<") and c.endswith(">"):
            return URIRef(c[1:-1])
        if c.startswith("http"):
            return URIRef(c)
        if ":" in c:
            p, l = c.split(":", 1)
            if p in self.ns:
                return URIRef(self.ns[p] + l)
        raise Error(f"cannot resolve '{curie}': unknown prefix (use --prefix p=IRI)")

    def kind(self, scale):
        types = set(self.g.objects(scale, RDF.type))
        if types & CARDINAL:
            return "cardinal"
        if types & ORDINAL:
            return "ordinal"
        if types & NOMINAL:
            return "nominal"
        raise Error(f"{scale} is not declared as an OM scale (Ratio, Interval, Ordinal or Nominal) in the graphs")

    def label(self, x):
        for l in self.g.objects(x, RDFS.label):
            return str(l)
        return local(x)

    def categories(self, scale):
        return set(self.g.objects(scale, OM.element))

    def rank(self, cat):
        r = self.g.value(cat, OM.rank)
        return None if r is None else float(r)

    def bounds(self, scale):
        lo = self.g.value(scale, QM.hasLowerBoundary)
        hi = self.g.value(scale, QM.hasUpperBoundary)
        return (None if lo is None else float(lo), None if hi is None else float(hi))

    def ranking(self, scale):
        return self.g.value(scale, QM.hasRankigFunction)


def parse_interval(text):
    m = INTERVAL.match(text)
    if not m:
        raise Error(f"malformed interval: '{text}' (use [a, b), (a, b], [a, INF)…)")
    a, b = number(m.group(2)), number(m.group(3))
    if a > b or (a == b and not (m.group(1) == "[" and m.group(4) == "]")):
        raise Error(f"empty interval: '{text}'")
    return (a, m.group(1) == "[", b, m.group(4) == "]")


def check_coverage(ctx, scale, intervals, errors, warnings):
    lo, hi = ctx.bounds(scale)
    iv = sorted(intervals, key=lambda t: (t[0], not t[1]))
    for (a1, ca1, b1, cb1), (a2, ca2, b2, cb2) in zip(iv, iv[1:]):
        if b1 > a2 or (b1 == a2 and cb1 and ca2):
            errors.append(f"{local(scale)}: intervals overlap at {fmt(a2)}")
        elif b1 < a2 or (b1 == a2 and not cb1 and not ca2):
            errors.append(f"{local(scale)}: gap between {fmt(b1)} and {fmt(a2)}")
    a0, ca0, _, _ = iv[0]
    _, _, bn, cbn = iv[-1]
    if lo is None:
        warnings.append(f"{local(scale)}: the scale declares no qm:hasLowerBoundary; the start of the range is not checked")
    elif a0 > lo or (a0 == lo and not ca0):
        errors.append(f"{local(scale)}: the range is not covered from its lower bound {fmt(lo)}")
    if hi is None:
        if not math.isinf(bn):
            warnings.append(f"{local(scale)}: the scale has no upper bound and the last interval ends at {fmt(bn)}; use INF if there is no maximum")
    elif bn < hi or (bn == hi and not cbn):
        errors.append(f"{local(scale)}: the range is not covered up to its upper bound {fmt(hi)} (included)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tsv")
    ap.add_argument("--output-scale", required=True, help="common scale of the quality model (CURIE or IRI)")
    ap.add_argument("--graphs", nargs="+", required=True, help="core, quality model and framework module")
    ap.add_argument("--prefix", action="append", default=[], help="p=IRI, to resolve CURIEs in the TSV")
    ap.add_argument("-o", "--out", default="-")
    ap.add_argument("--force", action="store_true", help="write even if there are coverage errors")
    args = ap.parse_args()

    prefixes = dict(p.split("=", 1) for p in args.prefix)
    ctx = Context(args.graphs, prefixes)
    output = ctx.iri(args.output_scale)
    kind_out = ctx.kind(output)
    cats_out = ctx.categories(output)

    rows_by_scale = {}
    with open(args.tsv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader((l for l in f if l.strip() and not l.lstrip().startswith("#")), delimiter="\t")
        for n, row in enumerate(reader, start=2):
            try:
                scale = ctx.iri(row["input_scale"])
            except KeyError:
                sys.exit("the TSV needs the header: input_scale<TAB>input<TAB>output")
            rows_by_scale.setdefault(scale, []).append((n, row["input"].strip(), row["output"].strip()))

    out = Graph()
    for p, n in ctx.ns.items():
        out.bind(p, n)
    out.bind("oquo", OQUO)
    errors, warnings = [], []

    for scale, rows in rows_by_scale.items():
        kind_in = ctx.kind(scale)
        cls = CLASSES[(kind_in, kind_out)]
        ns = Namespace(namespace_of(scale))
        base = f"{local(scale)}To{local(output)}"
        conv = ns[f"{base}Conversion"]
        out.add((conv, RDF.type, OWL.NamedIndividual))
        out.add((conv, RDF.type, OQUO[f"{cls}ScaleConversion"]))
        out.add((conv, RDFS.label, Literal(f"{ctx.label(scale)} to {ctx.label(output)} conversion", lang="en")))
        out.add((conv, RDFS.comment, Literal(f"The definition of the conversion between the scales <{scale}> and <{output}>.", lang="en")))
        out.add((conv, OQUO.hasInputScale, scale))
        out.add((conv, OQUO.hasOutputScale, output))

        intervals, cats_seen = [], []
        for i, (n, inp, outp) in enumerate(rows, start=1):
            suffix = "" if len(rows) == 1 else str(i)
            pm = ns[f"{base}Mapping{suffix}"]
            out.add((pm, RDF.type, OWL.NamedIndividual))
            out.add((pm, RDF.type, OQUO[f"{cls}ScalePointMapping"]))
            try:
                # --- input
                if kind_in == "cardinal":
                    a, ca, b, cb = parse_interval(inp)
                    intervals.append((a, ca, b, cb))
                    iv = ns[f"{base}Interval{suffix}"]
                    txt_in = f"{'[' if ca else '('}{fmt(a)}..{fmt(b)}{']' if cb else ')'}"
                    out.add((iv, RDF.type, OWL.NamedIndividual))
                    out.add((iv, RDF.type, OQUO.Interval))
                    out.add((iv, RDFS.label, Literal(f"interval {txt_in}", lang="en")))
                    out.add((iv, OQUO.hasIntervalLowerBoundType, OQUO.ClosedIntervalBound if ca else OQUO.OpenIntervalBound))
                    out.add((iv, OQUO.hasIntervalLowerValue, lit_double(a)))
                    out.add((iv, OQUO.hasIntervalUpperBoundType, OQUO.ClosedIntervalBound if cb else OQUO.OpenIntervalBound))
                    out.add((iv, OQUO.hasIntervalUpperValue, lit_double(b)))
                    out.add((pm, OQUO.hasInputCardinalInterval, iv))
                else:
                    cat = ctx.iri(inp)
                    if cat not in ctx.categories(scale):
                        raise Error(f"{local(cat)} is not an om:element of {local(scale)}")
                    cats_seen.append(cat)
                    r = ctx.rank(cat)
                    txt_in = f"{ctx.label(cat)}" + ("" if r is None else f" ({fmt(r).removesuffix('.0')})")
                    out.add((pm, OQUO.hasInputScaleCategory, cat))
                # --- output
                if kind_out == "cardinal":
                    lo, hi = ctx.bounds(output)
                    if kind_in == "cardinal":
                        m = LINEAR.match(outp)
                        if not m:
                            raise Error(f"malformed cardinal→cardinal output: '{outp}' (use slope*x+intercept, e.g. 100*x+0)")
                        slope = float(m.group(1))
                        intercept = float((m.group(2) or "0").replace(" ", ""))
                        out.add((pm, OQUO.hasSlope, lit_double(slope)))
                        out.add((pm, OQUO.hasIntercept, lit_double(intercept)))
                        txt_out = f"{fmt(slope).removesuffix('.0')} * x + {fmt(intercept).removesuffix('.0')}"
                        ends = [slope * x + intercept for x in (a, b) if not math.isinf(x)]
                    else:
                        v = float(outp)
                        out.add((pm, OQUO.hasOutputCardinalValue, lit_double(v)))
                        txt_out = fmt(v)
                        ends = [v]
                    for y in ends:
                        if (lo is not None and y < lo - 1e-9) or (hi is not None and y > hi + 1e-9):
                            raise Error(f"the output value {fmt(y)} is outside the bounds of {local(output)}")
                else:
                    cat_o = ctx.iri(outp)
                    if cat_o not in cats_out:
                        raise Error(f"{local(cat_o)} is not an om:element of {local(output)}")
                    out.add((pm, OQUO.hasOutputScaleCategory, cat_o))
                    r = ctx.rank(cat_o)
                    desc = ctx.g.value(cat_o, URIRef("http://purl.obolibrary.org/obo/IAO_0000115"))
                    txt_out = (fmt(r).removesuffix(".0") if r is not None else ctx.label(cat_o)) + (f" ({desc})" if desc else "")
                out.add((pm, RDFS.label, Literal(f"mapping {txt_in} -> {txt_out}", lang="en")))
                out.add((conv, OQUO.hasScalePointMapping, pm))
            except Error as e:
                errors.append(f"row {n}: {e}")

        if kind_in == "cardinal" and intervals:
            check_coverage(ctx, scale, intervals, errors, warnings)
        if kind_in != "cardinal":
            missing = ctx.categories(scale) - set(cats_seen)
            repeated = {c for c in cats_seen if cats_seen.count(c) > 1}
            if missing:
                errors.append(f"{local(scale)}: missing mappings for {', '.join(sorted(local(c) for c in missing))}")
            if repeated:
                errors.append(f"{local(scale)}: categories with more than one mapping: {', '.join(sorted(local(c) for c in repeated))}")
        if ctx.ranking(scale) and ctx.ranking(output) and ctx.ranking(scale) != ctx.ranking(output):
            warnings.append(f"{local(scale)}: its ranking function differs from that of the output scale; check that worse values go to worse categories")

    for w in warnings:
        print("WARNING:", w, file=sys.stderr)
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    if errors and not args.force:
        sys.exit(f"{len(errors)} errors; nothing was written (use --force to write anyway)")

    ttl = out.serialize(format="turtle")
    if args.out == "-":
        sys.stdout.write(ttl)
    else:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(ttl)
    print(f"{len(rows_by_scale)} conversions generated", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except Error as e:
        sys.exit(f"ERROR: {e}")
