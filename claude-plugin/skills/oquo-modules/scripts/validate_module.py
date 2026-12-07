#!/usr/bin/env python3
"""Checks the structure of an OQUO module (quality model or framework).

Usage:
    python3 validate_module.py MODULE.owl --with oquo-core.owl [model-qm.owl ...] [--reason]

MODULE is the module under review. --with takes the files it imports, directly or
indirectly (the core and, for a framework, its quality model), because PURLs are not always
reachable. With --reason, all graphs are merged without their owl:imports and consistency is
checked with HermiT (needs owlready2 and Java).

It prints ERROR for anything that breaks the OQUO conventions or would make conversions fail,
and WARNING for recommendations. It exits with code 1 if there are errors.
"""
import argparse
import math
import re
import sys

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import OWL, RDF, RDFS

OQUO = Namespace("https://purl.org/oquo#")
QM = Namespace("http://purl.org/net/QualityModel#")
OM = Namespace("http://www.wurvoc.org/vocabularies/om-1.8/")
OBO = Namespace("http://purl.obolibrary.org/obo/")
DC = Namespace("http://purl.org/dc/elements/1.1/")
DCT = Namespace("http://purl.org/dc/terms/")
VANN = Namespace("http://purl.org/vocab/vann/")
FOAF = Namespace("http://xmlns.com/foaf/0.1/")
SCHEMA = Namespace("http://schema.org/")
SCHEMA_S = Namespace("https://schema.org/")
PROV = Namespace("http://www.w3.org/ns/prov#")
SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")
IPO = Namespace("http://purl.org/ipo/core#")
DEF = OBO.IAO_0000115

CARDINAL = {OM.Ratio_scale, OM.Interval_scale, OM.Cardinal_scale}
VERSION = re.compile(r"/v\d+(\.\d+)*/?$")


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


def local(x):
    return re.split(r"[#/]", str(x))[-1]


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, ent, msg):
        self.errors.append(f"{local(ent) if ent is not None else '-'}: {msg}")

    def warning(self, ent, msg):
        self.warnings.append(f"{local(ent) if ent is not None else '-'}: {msg}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module")
    ap.add_argument("--with", dest="imports", nargs="*", default=[], help="imported files (core, quality model…)")
    ap.add_argument("--reason", action="store_true", help="check consistency with HermiT")
    args = ap.parse_args()

    m = load(args.module)
    full = Graph()
    for t in m:
        full.add(t)
    for f in args.imports:
        for t in load(f):
            full.add(t)
    rep = Report()

    # ------------------------------------------------------------ header
    onts = list(m.subjects(RDF.type, OWL.Ontology))
    if len(onts) != 1:
        sys.exit(f"the module must declare exactly one owl:Ontology (it has {len(onts)})")
    ont = onts[0]
    ns_mod = str(m.value(ont, VANN.preferredNamespaceUri) or (str(ont) + "#"))

    def prop(s, p, g=m):
        return list(g.objects(s, p))

    vi = m.value(ont, OWL.versionIRI)
    if vi is None:
        rep.error(ont, "missing owl:versionIRI")
    elif not str(vi).startswith(str(ont)) or not VERSION.search(str(vi)):
        rep.warning(ont, f"the versionIRI {vi} does not follow the pattern <IRI>/vX.Y.Z")
    imps = prop(ont, OWL.imports)
    if not imps:
        rep.error(ont, "imports nothing: it must import the core (quality model) or a quality model (framework)")
    for i in imps:
        if not VERSION.search(str(i)):
            rep.error(ont, f"imports {i} without a version IRI; import …/vX.Y.Z")
    for p, name, level in [
        (DC.title, "dc:title", "error"), (DC.description, "dc:description", "error"),
        (DC.creator, "dc:creator", "error"), (DCT.license, "dcterms:license", "error"),
        (DC.source, "dc:source", "error"), (DCT.created, "dcterms:created", "warning"),
        (DC.publisher, "dc:publisher", "warning"), (VANN.preferredNamespacePrefix, "vann:preferredNamespacePrefix", "error"),
        (VANN.preferredNamespaceUri, "vann:preferredNamespaceUri", "error"),
        (SCHEMA.codeRepository, "schema:codeRepository", "warning"), (FOAF.homepage, "foaf:homepage", "warning"),
    ]:
        vals = prop(ont, p) or (prop(ont, SCHEMA_S.codeRepository) if p == SCHEMA.codeRepository else [])
        if not vals:
            (rep.error if level == "error" else rep.warning)(ont, f"missing {name} in the header")
        elif p in (DC.creator, DC.source, DCT.license, SCHEMA.codeRepository, FOAF.homepage) and any(isinstance(v, Literal) for v in vals):
            rep.warning(ont, f"{name} should be an IRI, not a literal")
    if m.value(ont, VANN.preferredNamespaceUri) and str(m.value(ont, VANN.preferredNamespaceUri)) != str(ont) + "#":
        rep.warning(ont, "vann:preferredNamespaceUri is not <ontology IRI>#")

    # ------------------------------------------------------------ hierarchy helpers
    def supers(c, seen=None):
        seen = seen if seen is not None else set()
        for s in full.objects(c, RDFS.subClassOf):
            if isinstance(s, URIRef) and s not in seen:
                seen.add(s)
                supers(s, seen)
        for s in full.objects(c, OWL.equivalentClass):
            if isinstance(s, URIRef) and s not in seen:
                seen.add(s)
                supers(s, seen)
        return seen

    def is_sub(c, parent):
        return c == parent or parent in supers(c)

    def types(x):
        ts = set(full.objects(x, RDF.type))
        for t in list(ts):
            ts |= supers(t)
        return ts

    def restrictions(c, g=full):
        for b in g.objects(c, RDFS.subClassOf):
            if isinstance(b, BNode) and (b, RDF.type, OWL.Restriction) in g:
                yield b

    def union_of(x):
        if isinstance(x, URIRef):
            return {x}
        lst = full.value(x, OWL.unionOf)
        return set(Collection(full, lst)) if lst is not None else set()

    def texts(x, definition=True):
        if not prop(x, RDFS.label):
            rep.error(x, "missing rdfs:label")
        if definition and not (prop(x, DEF) or prop(x, SKOS.definition)):
            rep.error(x, "missing definition (obo:IAO_0000115)")

    classes = {c for c in m.subjects(RDF.type, OWL.Class) if isinstance(c, URIRef)}
    foreign = [c for c in classes if not str(c).startswith(ns_mod) and list(m.objects(c, RDFS.subClassOf))]
    for c in foreign:
        rep.warning(c, "the module adds axioms to a class of another namespace (ontology hijacking?)")

    chars = {c for c in classes if str(c).startswith(ns_mod) and is_sub(c, QM.QualityCharacteristic) and c != QM.QualityCharacteristic}
    metrics = {c for c in classes if str(c).startswith(ns_mod) and is_sub(c, QM.QualityMeasure)}
    issues = {c for c in classes if str(c).startswith(ns_mod) and (is_sub(c, OQUO.IssueByNonConformity) or is_sub(c, OQUO.IssueBySeverity) or is_sub(c, IPO.Issue))}

    scales = {s for s in m.subjects(RDF.type, None) if isinstance(s, URIRef) and str(s).startswith(ns_mod)
              and types(s) & (CARDINAL | {OM.Ordinal_scale, OM.Nominal_scale, OM.Measurement_scale})}

    def check_scale(s, raw):
        texts(s)
        rf = prop(s, QM.hasRankigFunction, full)
        if len(rf) != 1 or rf[0] not in (QM.HigherBest, QM.LowerBest):
            rep.error(s, "needs exactly one qm:hasRankigFunction (qm:HigherBest or qm:LowerBest)")
        ts = types(s)
        if raw and OQUO.RawScale not in ts:
            rep.error(s, "the scale of a metric must also be an oquo:RawScale")
        if ts & CARDINAL:
            lo, hi = full.value(s, QM.hasLowerBoundary), full.value(s, QM.hasUpperBoundary)
            if lo is None:
                rep.warning(s, "cardinal scale without qm:hasLowerBoundary")
            if not raw and hi is None:
                rep.warning(s, "cardinal common scale without qm:hasUpperBoundary")
        elif ts & {OM.Ordinal_scale, OM.Nominal_scale}:
            els = prop(s, OM.element, full)
            if len(els) < 2:
                rep.error(s, "an ordinal or nominal scale needs at least two om:element")
            for e in els:
                texts(e)
                if OM.Ordinal_scale in ts:
                    if full.value(e, OM.rank) is None:
                        rep.error(e, "ordinal category without om:rank")
                    if QM.OrdinalScaleItem not in types(e) and OM.Ordered_measurement_scale_category not in types(e):
                        rep.error(e, "the category must be a qm:OrdinalScaleItem (ordinal mappings require it)")
            ranks = [full.value(e, OM.rank) for e in els]
            if OM.Ordinal_scale in ts and len(set(ranks)) != len(ranks):
                rep.error(s, "several categories have the same om:rank")
        else:
            rep.error(s, "is not of any known OM scale class (Ratio, Interval, Ordinal or Nominal)")

    # ------------------------------------------------------------ level 2: quality model
    if chars:
        print(f"Quality model: {len(chars)} characteristics")
        for c in chars:
            texts(c)
            if not prop(c, RDFS.comment):
                rep.warning(c, "missing rdfs:comment")
            if not prop(c, DC.source):
                rep.warning(c, "missing dc:source (every characteristic has it in the published modules)")
            subs_some, subs_only = set(), set()
            for r in restrictions(c, m):
                if m.value(r, OWL.onProperty) == QM.hasSubCharacteristic:
                    if m.value(r, OWL.someValuesFrom) is not None:
                        subs_some.add(m.value(r, OWL.someValuesFrom))
                    if m.value(r, OWL.allValuesFrom) is not None:
                        subs_only |= union_of(m.value(r, OWL.allValuesFrom))
            if subs_some and not subs_only:
                rep.warning(c, "has subcharacteristics but no qm:hasSubCharacteristic only (…) closure")
            if subs_only and subs_only != subs_some:
                rep.error(c, "the only closure does not match the some restrictions on qm:hasSubCharacteristic")
            for s in subs_some:
                if s not in chars and not is_sub(s, QM.QualityCharacteristic):
                    rep.error(c, f"the subcharacteristic {local(s)} is not a qm:QualityCharacteristic")
            if QM.QualityCharacteristic not in set(m.objects(c, RDFS.subClassOf)):
                rep.warning(c, "is not a direct subclass of qm:QualityCharacteristic")
        disj = set()
        for d in m.subjects(RDF.type, OWL.AllDisjointClasses):
            disj |= set(Collection(m, m.value(d, OWL.members)))
        if chars - disj:
            rep.warning(None, f"{len(chars - disj)} characteristics are not in the owl:AllDisjointClasses")
        commons = [s for s in scales if OQUO.RawScale not in types(s)]
        if not commons:
            rep.error(None, "the quality model defines no common scale")
        for s in commons:
            check_scale(s, raw=False)

    # ------------------------------------------------------------ level 3: framework
    if metrics:
        print(f"Framework: {len(metrics)} metrics")
        available = {c for c in full.subjects(RDF.type, OWL.Class) if isinstance(c, URIRef) and is_sub(c, QM.QualityCharacteristic)}
        if chars:
            rep.warning(None, "the module defines both characteristics and metrics: separate the quality model from the framework")
        metric_scales = {}
        for c in metrics:
            texts(c)
            for p, n in [(RDFS.comment, "rdfs:comment"), (DC.source, "dc:source")]:
                if not prop(c, p):
                    rep.warning(c, f"missing {n}")
            sc, pos, neg, closure = [], set(), set(), {}
            for r in restrictions(c, m):
                p = m.value(r, OWL.onProperty)
                if p == QM.hasScale and m.value(r, OWL.hasValue) is not None:
                    sc.append(m.value(r, OWL.hasValue))
                elif p in (OQUO.measuresCharacteristicPositively, OQUO.measuresCharacteristicNegatively):
                    if m.value(r, OWL.someValuesFrom) is not None:
                        (pos if p == OQUO.measuresCharacteristicPositively else neg).add(m.value(r, OWL.someValuesFrom))
                    if m.value(r, OWL.allValuesFrom) is not None:
                        closure.setdefault(p, set()).update(union_of(m.value(r, OWL.allValuesFrom)))
            if len(sc) != 1:
                rep.error(c, f"needs exactly one qm:hasScale value <raw scale> restriction (has {len(sc)})")
            else:
                metric_scales[c] = sc[0]
                if sc[0] not in scales:
                    rep.error(c, f"its scale {local(sc[0])} is not defined in the module")
            if not pos and not neg:
                rep.warning(c, "measures no characteristic: only correct for an informative metric (oquo:measuresCharacteristicPositively/Negatively some …)")
            for ch in pos | neg:
                if ch not in available:
                    rep.error(c, f"{local(ch)} is not a characteristic of the imported model (missing --with file or a typo?)")
            for p, group in [(OQUO.measuresCharacteristicPositively, pos), (OQUO.measuresCharacteristicNegatively, neg)]:
                if group and p not in closure:
                    rep.warning(c, f"missing the only closure of {local(p)}")
                elif group and closure[p] != group:
                    rep.error(c, f"the only closure of {local(p)} does not match its some restrictions")
            if pos & neg:
                rep.error(c, f"measures {', '.join(local(x) for x in pos & neg)} both positively and negatively")

        used = list(metric_scales.values())
        for s in {x for x in used if used.count(x) > 1}:
            rep.warning(s, "shared by several metrics; the usual practice is one raw scale per metric")
        for s in set(used) & scales:
            check_scale(s, raw=True)

        # conversions
        convs = {}
        for cv in m.subjects(OQUO.hasInputScale, None):
            convs.setdefault(m.value(cv, OQUO.hasInputScale), []).append(cv)
        outputs = set()
        for s_in, lst in convs.items():
            for cv in lst:
                s_out = full.value(cv, OQUO.hasOutputScale)
                outputs.add(s_out)
                check_conversion(full, cv, s_in, s_out, types, rep)
            outs = [full.value(cv, OQUO.hasOutputScale) for cv in lst]
            for o in {x for x in outs if outs.count(x) > 1}:
                rep.error(s_in, f"has several conversions to {local(o)}")
        if len(outputs) > 1:
            rep.warning(None, f"conversions go to several output scales: {', '.join(local(x) for x in outputs)}")
        for s_out in outputs:
            if s_out is not None and OQUO.RawScale in types(s_out):
                rep.warning(s_out, "there are conversions to a raw scale (chained conversions): check there are no cycles")
        for c, s in metric_scales.items():
            if s not in convs:
                rep.warning(c, "has no conversion to the common scale: its values will not be aggregated (only correct if it is informative)")

        # issues and agent
        for c in issues:
            if not (prop(c, DEF) or prop(c, SKOS.definition)):
                rep.error(c, "issue type without a definition")
            if not prop(c, RDFS.label):
                rep.error(c, "missing rdfs:label")
        agents = [a for a in m.subjects(RDF.type, PROV.SoftwareAgent) if str(a).startswith(ns_mod)]
        if not agents:
            rep.error(None, "missing the software agent (prov:SoftwareAgent) of the framework")
        for a in agents:
            texts(a)
            for p, n in [(DC.source, "dc:source"), (FOAF.homepage, "foaf:homepage"), (DC.creator, "dc:creator")]:
                if not prop(a, p):
                    rep.warning(a, f"missing {n} on the agent")
            if not (prop(a, SCHEMA.codeRepository) or prop(a, SCHEMA_S.codeRepository)):
                rep.warning(a, "missing schema:codeRepository on the agent")
            if prop(a, SCHEMA.softwareVersion) or prop(a, SCHEMA_S.softwareVersion):
                rep.error(a, "the module's agent must not have a version (it goes in a per-version agent, in the results)")
        print(f"  {len(scales)} scales, {sum(len(v) for v in convs.values())} conversions, {len(issues)} issue types, {len(agents)} agent(s)")

    if not chars and not metrics:
        rep.error(None, f"no characteristic or metric found in the namespace {ns_mod} (missing --with files?)")

    if args.reason:
        reason(full, rep)

    for w in sorted(rep.warnings):
        print("WARNING:", w)
    for e in sorted(rep.errors):
        print("ERROR:", e)
    print(f"\n{len(rep.errors)} errors, {len(rep.warnings)} warnings")
    sys.exit(1 if rep.errors else 0)


def check_conversion(full, cv, s_in, s_out, types, rep):
    def kind(s):
        ts = types(s)
        if ts & CARDINAL:
            return "Cardinal"
        if OM.Ordinal_scale in ts:
            return "Ordinal"
        if OM.Nominal_scale in ts:
            return "Nominal"
        return None

    if s_out is None:
        rep.error(cv, "missing oquo:hasOutputScale")
        return
    ki, ko = kind(s_in), kind(s_out)
    if ki is None or ko is None:
        rep.error(cv, "cannot determine the type of the input or output scale (missing --with file?)")
        return
    expected = OQUO[f"{ki}To{ko}ScaleConversion"]
    if expected not in set(full.objects(cv, RDF.type)):
        rep.error(cv, f"should be a {local(expected)} ({ki.lower()} → {ko.lower()})")
    pms = list(full.objects(cv, OQUO.hasScalePointMapping))
    if not pms:
        rep.error(cv, "has no oquo:hasScalePointMapping")
        return
    cls_pm = OQUO[f"{ki}To{ko}ScalePointMapping"]
    intervals, cats = [], []
    for pm in pms:
        if cls_pm not in set(full.objects(pm, RDF.type)):
            rep.error(pm, f"should be a {local(cls_pm)}")
        if not list(full.objects(pm, RDFS.label)):
            rep.warning(pm, "mapping without rdfs:label")
        if ki == "Cardinal":
            ivs = list(full.objects(pm, OQUO.hasInputCardinalInterval))
            if len(ivs) != 1:
                rep.error(pm, "needs exactly one oquo:hasInputCardinalInterval")
                continue
            iv = ivs[0]
            try:
                lo = float(full.value(iv, OQUO.hasIntervalLowerValue))
                hi = float(full.value(iv, OQUO.hasIntervalUpperValue))
                cl = full.value(iv, OQUO.hasIntervalLowerBoundType) == OQUO.ClosedIntervalBound
                ch = full.value(iv, OQUO.hasIntervalUpperBoundType) == OQUO.ClosedIntervalBound
                if full.value(iv, OQUO.hasIntervalLowerBoundType) is None or full.value(iv, OQUO.hasIntervalUpperBoundType) is None:
                    raise TypeError
                intervals.append((lo, cl, hi, ch))
            except (TypeError, ValueError):
                rep.error(iv, "incomplete interval: needs lower and upper values and bound types")
        else:
            c = full.value(pm, OQUO.hasInputScaleCategory)
            if c is None:
                rep.error(pm, "missing oquo:hasInputScaleCategory")
            else:
                cats.append(c)
        if ko == "Cardinal" and ki == "Cardinal":
            if full.value(pm, OQUO.hasSlope) is None or full.value(pm, OQUO.hasIntercept) is None:
                rep.error(pm, "a cardinal → cardinal mapping needs oquo:hasSlope and oquo:hasIntercept")
        elif ko == "Cardinal":
            if full.value(pm, OQUO.hasOutputCardinalValue) is None:
                rep.error(pm, "missing oquo:hasOutputCardinalValue")
        else:
            oc = full.value(pm, OQUO.hasOutputScaleCategory)
            if oc is None:
                rep.error(pm, "missing oquo:hasOutputScaleCategory")
            elif oc not in set(full.objects(s_out, OM.element)):
                rep.error(pm, f"{local(oc)} is not a category of {local(s_out)}")
    if intervals:
        iv = sorted(intervals, key=lambda t: (t[0], not t[1]))
        for (a1, ca1, b1, cb1), (a2, ca2, b2, cb2) in zip(iv, iv[1:]):
            if b1 > a2 or (b1 == a2 and cb1 and ca2):
                rep.error(cv, f"intervals overlap at {a2}")
            elif b1 < a2 or (b1 == a2 and not cb1 and not ca2):
                rep.error(cv, f"gap between {b1} and {a2}")
        lo, hi = full.value(s_in, QM.hasLowerBoundary), full.value(s_in, QM.hasUpperBoundary)
        if lo is not None and (iv[0][0] > float(lo) or (iv[0][0] == float(lo) and not iv[0][1])):
            rep.error(cv, f"does not cover the lower bound {lo} of {local(s_in)}")
        if hi is not None and (iv[-1][2] < float(hi) or (iv[-1][2] == float(hi) and not iv[-1][3])):
            rep.error(cv, f"does not cover the upper bound {hi} of {local(s_in)}")
        if hi is None and not math.isinf(iv[-1][2]):
            rep.warning(cv, f"{local(s_in)} has no upper bound and the last interval ends at {iv[-1][2]} (INF?)")
    if cats:
        every = set(full.objects(s_in, OM.element))
        if every - set(cats):
            rep.error(cv, f"missing mappings for {', '.join(sorted(local(c) for c in every - set(cats)))}")
        if len(cats) != len(set(cats)):
            rep.error(cv, "some input categories have more than one mapping")


def reason(full, rep):
    """Merges the graphs without owl:imports and runs HermiT (the one shipped with owlready2) from the command line.

    The owlready2 API is not used because it rewrites "INF"^^xsd:double as "inf", which HermiT rejects.
    """
    import os
    import subprocess
    import tempfile

    try:
        import owlready2
    except ImportError:
        rep.warning(None, "not reasoned: install owlready2 (pip install owlready2), which ships HermiT, and Java")
        return
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from convert import fix_infinities

    g = Graph()
    for t in full:
        if t[1] != OWL.imports:
            g.add(t)
    fix_infinities(g)
    tmp = tempfile.NamedTemporaryFile(suffix=".owl", delete=False)
    tmp.close()
    g.serialize(tmp.name, format="xml")
    base = os.path.join(os.path.dirname(owlready2.__file__), "hermit")
    cp = os.pathsep.join([base, os.path.join(base, "HermiT.jar")])
    try:
        r = subprocess.run(["java", "-Xmx2000M", "-cp", cp, "org.semanticweb.HermiT.cli.CommandLine",
                            "-k", "-U", "file://" + os.path.abspath(tmp.name)],
                           capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        rep.warning(None, "not reasoned: Java not found")
        return
    except subprocess.TimeoutExpired:
        rep.warning(None, "not reasoned: HermiT took more than 10 minutes")
        return
    finally:
        os.unlink(tmp.name)
    output = r.stdout + r.stderr
    if "InconsistentOntologyException" in output:
        rep.error(None, "HermiT: the ontology (module + imports) is inconsistent")
        print("HermiT: inconsistent")
        return
    if "is satisfiable" not in output:
        useful = [l for l in output.splitlines() if "JAVA_TOOL_OPTIONS" not in l and "_JAVA_OPTIONS" not in l]
        rep.warning(None, "could not reason: " + " | ".join(useful[:3])[:300])
        return
    unsat = []
    if "Classes equivalent to 'owl:Nothing':" in r.stdout:
        for l in r.stdout.split("Classes equivalent to 'owl:Nothing':", 1)[1].splitlines():
            l = l.strip()
            if l and l != "owl:Nothing" and not l.startswith("Picked up"):
                unsat.append(l.strip("<>"))
    for c in unsat:
        rep.error(None, f"unsatisfiable class: {c}")
    print("HermiT: consistent" + ("" if not unsat else f", with {len(unsat)} unsatisfiable classes"))


if __name__ == "__main__":
    main()
