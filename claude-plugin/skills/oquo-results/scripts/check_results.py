#!/usr/bin/env python3
"""Checks OQUO-compliant evaluation results and, optionally, computes characteristic scores.

Usage:
    python3 check_results.py RESULTS.ttl [MORE.ttl ...] [--with MODULE.owl ...]
                             [--shacl SHAPES.ttl] [--scores]

RESULTS are the files produced by /toOquoModel, /applyModel or
InstanceCreator.createObservationsAndApplyModel. These are self-contained: they include the
OQUO module of the framework and the ontologies it imports. If a file only has the
observations (/toOquoObservation), pass the module and its imports with --with.

The script reports, per framework (the software agent, grouping versions together):
  - evaluations, evaluated subjects, raw values, converted values and issues;
  - raw values that were not converted, split into metrics whose module defines no
    conversion (correct only for informative metrics) and values that fall outside every
    point mapping of the conversion (a gap in the thresholds of the module);
  - observations whose metric, scale or issue type is not defined in the loaded modules.

--shacl validates the merged graph with pySHACL (pip install pyshacl). Use the shapes of the
OQUO version the module imports, e.g.
https://raw.githubusercontent.com/tecnomod-um/oquo/v2.2.2/SHACL/oquo-shapes.ttl (download it first).

--scores computes, per characteristic and framework, the mean of the converted values of the
metrics that measure it (the aggregation method of OQuaRE). Values of metrics that measure a
characteristic negatively are inverted on the common scale: (min + max) - v, where min and max
are the lowest and highest ranks of an ordinal scale (6 - v on the OQuaRE scale) or the bounds
of a cardinal scale (100 - v on a percentage scale). Each score shows, in brackets, the number
of metric-characteristic associations averaged. Tools that evaluate each entity (such as HURON)
produce values for the whole resource and for each term: use --subject-type to score only one
level, e.g. --subject-type http://www.w3.org/2002/07/owl#Ontology.

Exit code: 1 if SHACL validation fails or some metric, scale or issue type is undefined.
"""
import argparse
import sys
from collections import Counter, defaultdict

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

EVAL = Namespace("http://purl.org/net/EvaluationResult#")
OQUO = Namespace("https://purl.org/oquo#")
QM = Namespace("http://purl.org/net/QualityModel#")
OM = Namespace("http://www.wurvoc.org/vocabularies/om-1.8/")
OBOE = Namespace("http://ecoinformatics.org/oboe/oboe.1.2/oboe-core.owl#")
PROV = Namespace("http://www.w3.org/ns/prov#")
DCT = Namespace("http://purl.org/dc/terms/")
IPO = Namespace("http://purl.org/ipo/core#")


def load(files):
    g = Graph()
    for f in files:
        if f.endswith((".ttl", ".n3")):
            g.parse(f, format="turtle")
        elif f.endswith(".nt"):
            g.parse(f, format="nt")
        else:
            try:
                g.parse(f, format="xml")
            except Exception:
                g.parse(f)
    return g


def local(x):
    s = str(x)
    return s.rsplit("#", 1)[-1] if "#" in s else s.rsplit("/", 1)[-1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", nargs="+")
    ap.add_argument("--with", dest="extra", nargs="*", default=[], help="module and imports, if not in the results")
    ap.add_argument("--shacl", help="path of the OQUO SHACL shapes")
    ap.add_argument("--scores", action="store_true", help="compute characteristic scores")
    ap.add_argument("--subject-type", help="with --scores, only values of evaluations whose subject has this type "
                                           "(e.g. http://www.w3.org/2002/07/owl#Ontology for ontology-level values)")
    args = ap.parse_args()

    g = load(args.results + args.extra)
    failed = False

    def framework(agent):
        return g.value(agent, DCT.isVersionOf) or agent

    def is_measure_class(c):
        return QM.QualityMeasure in set(g.transitive_objects(c, RDFS.subClassOf))

    # --------------------------------------------------------------- inventory
    evaluations = set(g.subjects(RDF.type, EVAL.Evaluation))
    stats = defaultdict(Counter)
    subjects = defaultdict(set)
    raw_values = []                       # (framework, qv, scale, metric class, value)
    converted_from = defaultdict(set)     # raw qv -> scales of its converted values
    undefined = Counter()
    subject_types = {}                    # raw qv -> types of the evaluated subject

    for ev in evaluations:
        agents = list(g.objects(ev, PROV.wasAssociatedWith))
        fw = framework(agents[0]) if agents else URIRef("urn:no-agent")
        stats[fw]["evaluations"] += 1
        for s in g.objects(ev, EVAL.evaluatedSubject):
            subjects[fw].add(s)
        for i in g.objects(ev, OQUO.hasDetectedIssue):
            stats[fw]["issues"] += 1
            for t in g.objects(i, RDF.type):
                if not (t, RDF.type, OWL.Class) in g:
                    undefined[f"issue type {t}"] += 1

    for qv in set(g.subjects(RDF.type, EVAL.QualityValue)):
        ev = g.value(qv, EVAL.obtainedFrom)
        agent = g.value(qv, PROV.wasAttributedTo)
        fw = framework(agent) if agent is not None else URIRef("urn:no-agent")
        src = g.value(qv, PROV.wasDerivedFrom)
        scale = g.value(qv, EVAL.isMeasuredOnScale)
        if src is not None:
            stats[fw]["converted values"] += 1
            converted_from[src].add(scale)
            continue
        stats[fw]["raw values"] += 1
        measure = g.value(qv, EVAL.forMeasure)
        metric = next((t for t in g.objects(measure, RDF.type) if t != OBOE.Measurement), None)
        if metric is None or not is_measure_class(metric):
            undefined[f"metric {metric}"] += 1
        if scale is None or (scale, QM.hasRankigFunction, None) not in g or not (
                set(g.objects(scale, RDF.type)) - {OQUO.RawScale}):
            undefined[f"scale {scale}"] += 1
        raw_values.append((fw, qv, scale, metric, g.value(qv, EVAL.hasLiteralValue)))
        subject_types[qv] = {t for s in g.objects(ev, EVAL.evaluatedSubject) for t in g.objects(s, RDF.type)}

    conversions_from = defaultdict(list)
    for cv in g.subjects(OQUO.hasInputScale, None):
        conversions_from[g.value(cv, OQUO.hasInputScale)].append(cv)

    print(f"{len(evaluations)} evaluations in {len(args.results)} file(s)\n")
    for fw in sorted(stats, key=str):
        st = stats[fw]
        print(f"{local(fw)}: {st['evaluations']} evaluations, {len(subjects[fw])} subjects, "
              f"{st['raw values']} raw values, {st['converted values']} converted values, {st['issues']} issues")
        if st["raw values"] and not st["converted values"]:
            print("  no converted values: the module was not applied to these results (they come from "
                  "/toOquoObservation, or the module has no conversions). Use /toOquoModel or /applyModel.")
            continue
        no_conv, outside = Counter(), defaultdict(list)
        for f, qv, scale, metric, value in raw_values:
            if f != fw or qv in converted_from:
                continue
            if scale not in conversions_from:
                no_conv[local(metric)] += 1
            else:
                outside[local(metric)].append(str(value))
        if no_conv:
            print(f"  {sum(no_conv.values())} raw values not converted because the module defines no conversion "
                  f"for their scale (correct only for informative metrics):")
            for m, n in sorted(no_conv.items()):
                print(f"    {m}: {n}")
        if outside:
            print(f"  {sum(len(v) for v in outside.values())} raw values not converted because they match no point "
                  f"mapping (gap in the thresholds of the module):")
            for m, vals in sorted(outside.items()):
                shown = ", ".join(sorted(set(vals))[:5]) + (" …" if len(set(vals)) > 5 else "")
                print(f"    {m}: {len(vals)} value(s): {shown}")
    if undefined:
        failed = True
        print("\nNot defined in the loaded modules (missing --with, wrong IRI in the converter, or module not applied):")
        for k, n in sorted(undefined.items()):
            print(f"  {k} ({n} times)")

    # --------------------------------------------------------------- scores
    if args.scores:
        print("\nScores per characteristic (mean of converted values; negative associations inverted):")
        assoc = defaultdict(list)   # metric -> [(characteristic, negative?)]
        for metric in {m for _, _, _, m, _ in raw_values if m is not None}:
            for b in g.objects(metric, RDFS.subClassOf):
                p = g.value(b, OWL.onProperty)
                c = g.value(b, OWL.someValuesFrom)
                if c is not None and p in (OQUO.measuresCharacteristicPositively, OQUO.measuresCharacteristicNegatively):
                    assoc[metric].append((c, p == OQUO.measuresCharacteristicNegatively))
        wanted = URIRef(args.subject_type) if args.subject_type else None
        raw_by_qv = {qv: (fw, metric) for fw, qv, _, metric, _ in raw_values
                     if wanted is None or wanted in subject_types.get(qv, set())}
        generic = {EVAL.EvaluationSubject, OBOE.Entity, IPO.Asset, EVAL.EvaluationData, OQUO.EvaluationInputData}
        signatures = {frozenset(t - generic) for t in subject_types.values()}
        if wanted is None and len(signatures) > 1:
            print("  [!] the evaluated subjects have several types (e.g. the ontology and its terms); the scores mix "
                  "them. Use --subject-type to score one level.")

        def extremes(scale):
            ranks = [float(g.value(e, OM.rank)) for e in g.objects(scale, OM.element) if g.value(e, OM.rank) is not None]
            if ranks:
                return min(ranks), max(ranks)
            lo, hi = g.value(scale, QM.hasLowerBoundary), g.value(scale, QM.hasUpperBoundary)
            return (float(lo), float(hi)) if lo is not None and hi is not None else None

        scores = defaultdict(list)
        warned = set()
        for qv in set(g.subjects(PROV.wasDerivedFrom, None)):
            src = g.value(qv, PROV.wasDerivedFrom)
            if src not in raw_by_qv:
                continue
            fw, metric = raw_by_qv[src]
            scale = g.value(qv, EVAL.isMeasuredOnScale)
            if (scale, RDF.type, OQUO.RawScale) in g:
                continue  # intermediate value of a chained conversion
            try:
                v = float(g.value(qv, EVAL.hasLiteralValue))
            except (TypeError, ValueError):
                continue
            for c, negative in assoc.get(metric, []):
                if negative:
                    ext = extremes(scale)
                    if ext is None:
                        if scale not in warned:
                            print(f"  [!] cannot invert values on {local(scale)}: no ranks or bounds")
                            warned.add(scale)
                        continue
                    v2 = ext[0] + ext[1] - v
                else:
                    v2 = v
                scores[(c, fw, scale)].append(v2)
        for (c, fw, scale) in sorted(scores, key=lambda k: (local(k[0]), local(k[1]))):
            vals = scores[(c, fw, scale)]
            print(f"  {local(c):45s} {local(fw):30s} {sum(vals) / len(vals):8.3f} ({len(vals)})  [{local(scale)}]")

    # --------------------------------------------------------------- SHACL
    if args.shacl:
        try:
            from pyshacl import validate
        except ImportError:
            sys.exit("pyshacl is not installed: pip install pyshacl")
        shapes = load([args.shacl])
        conforms, _, text = validate(g, shacl_graph=shapes, inference="none")
        print(f"\nSHACL: {'conforms' if conforms else 'does NOT conform'}")
        if not conforms:
            failed = True
            lines = text.splitlines()
            print("\n".join(lines[:60]) + ("\n…" if len(lines) > 60 else ""))

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
