#!/usr/bin/env python3
"""Template of a converter from the output of an evaluation tool to OQUO-compliant RDF.

Copy this file, adapt the CONFIGURATION block and read_tool_output() to your tool, and run it.
As an example, it is filled in for FOOPS! 0.4.0 and its module oquo-foops.

What it does:
  1. Reads the output of the tool (read_tool_output) as a list of records.
  2. Loads the OQUO module of the framework and takes from it, for each metric, its raw
     scale and ranking function, and checks that every metric and issue type exists.
     Nothing is built by naming convention, so a wrong IRI fails here, not in the results.
  3. Builds one observation per record, in the JSON format of oquo-instance-creator-endpoint.
  4. Sends them to /toOquoModel, which returns the observations as RDF together with the
     module, its imports and the values converted to the scale of the quality model.

Usage:
    python3 converter_template.py TOOL_OUTPUT --module oquo-foops.owl -o oquo_model.ttl \
        [--endpoint https://semantics.inf.um.es/oquo-instance-creator/] \
        [--data-namespace https://example.org/my-evaluations/] \
        [--observations observations.json] [--no-model]

  --module          the module file (or its URL), to read the metrics, scales and issue types.
  --module-iri      the IRI sent to /toOquoModel (default: MODULE_IRI). The service must be
                    able to download it, and its imports must resolve too.
  --observations    also writes the observations sent (useful to inspect them).
  --no-model        calls /toOquoObservation instead: observations only, no module, no
                    converted values.
  --dry-run         builds and checks the observations, writes them with --observations,
                    and does not call the service.

Needs: pip install rdflib requests
"""
import argparse
import json
import sys
from datetime import datetime, timezone

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

QM = Namespace("http://purl.org/net/QualityModel#")
OQUO = Namespace("https://purl.org/oquo#")
PROV = Namespace("http://www.w3.org/ns/prov#")

# =============================================================== CONFIGURATION (adapt it)
MODULE_IRI = "https://purl.org/oquo-foops"                     # PURL of the framework module
MODULE_NS = "https://purl.org/oquo-foops#"
AGENT_IRI = MODULE_NS + "foops-software-agent"                 # software agent defined in the module
TOOL_VERSION = "0.4.0"                                         # exact version (or commit) of the tool run
DEFAULT_ENDPOINT = "https://semantics.inf.um.es/oquo-instance-creator/"
SUBJECT_TYPE = "http://www.w3.org/2002/07/owl#Ontology"        # type of the evaluated resource
                                                               # (void:Dataset for a knowledge graph, …)

# Identifier used by the tool -> local name of the metric in the module, one entry per metric or
# check. Explicit, never derived: the tool's identifiers are not OQUO IRIs (see "IRIs" in the
# oquo-modules skill). Any identifier missing here stops the conversion.
METRICS = {
    "https://w3id.org/foops/test/CN1": "ContentNegotiationMetric",
    "https://w3id.org/foops/test/DOC1": "HTMLDocumentationMetric",
    "https://w3id.org/foops/test/FIND1": "OntologyPrefixDeclaredMetric",
    "https://w3id.org/foops/test/FIND2": "PrefixInCommunityRegistryMetric",
    "https://w3id.org/foops/test/FIND3": "OntologyInMetadataRegistryMetric",
    "https://w3id.org/foops/test/FIND_3_BIS": "MetadataAccessibleWithoutOntologyMetric",
    "https://w3id.org/foops/test/HTTP1": "OpenProtocolMetric",
    "https://w3id.org/foops/test/OM1": "MinimumMetadataMetric",
    "https://w3id.org/foops/test/OM2": "RecommendedMetadataMetric",
    "https://w3id.org/foops/test/OM3": "DetailedMetadataMetric",
    "https://w3id.org/foops/test/OM4.1": "LicenseAvailableMetric",
    "https://w3id.org/foops/test/OM4.2": "LicenseResolvableMetric",
    "https://w3id.org/foops/test/OM5.1": "BasicProvenanceMetadataMetric",
    "https://w3id.org/foops/test/OM5.2": "DetailedProvenanceMetadataMetric",
    "https://w3id.org/foops/test/PURL1": "PersistentURLMetric",
    "https://w3id.org/foops/test/RDF1": "RDFAvailabilityMetric",
    "https://w3id.org/foops/test/URI1": "OntologyURIResolvableMetric",
    "https://w3id.org/foops/test/URI2": "ConsistentOntologyIDMetric",
    "https://w3id.org/foops/test/VER1": "VersionIRIDeclaredMetric",
    "https://w3id.org/foops/test/VER2": "VersionIRIResolvableMetric",
    "https://w3id.org/foops/test/VOC1": "MetadataVocabularyReuseMetric",
    "https://w3id.org/foops/test/VOC2": "VocabularyReuseMetric",
    "https://w3id.org/foops/test/VOC3": "TermLabelsMetric",
    "https://w3id.org/foops/test/VOC4": "TermDefinitionsMetric",
}
# Identifier used by the tool -> local name of the issue type reported when it fails (optional)
ISSUES = {
    "https://w3id.org/foops/test/CN1": "ContentNegotiationNotSupportedIssue",
    "https://w3id.org/foops/test/DOC1": "NoHTMLDocumentationIssue",
    "https://w3id.org/foops/test/FIND1": "PrefixNotDeclaredIssue",
    "https://w3id.org/foops/test/FIND2": "PrefixNotInCommunityRegistryIssue",
    "https://w3id.org/foops/test/FIND3": "OntologyNotInMetadataRegistryIssue",
    "https://w3id.org/foops/test/FIND_3_BIS": "MetadataNotAccessibleWithoutOntologyIssue",
    "https://w3id.org/foops/test/HTTP1": "NoOpenProtocolIssue",
    "https://w3id.org/foops/test/OM1": "MissingMinimumMetadataIssue",
    "https://w3id.org/foops/test/OM2": "MissingRecommendedMetadataIssue",
    "https://w3id.org/foops/test/OM3": "MissingDetailedMetadataIssue",
    "https://w3id.org/foops/test/OM4.1": "NoLicenseIssue",
    "https://w3id.org/foops/test/OM4.2": "LicenseNotResolvableIssue",
    "https://w3id.org/foops/test/OM5.1": "MissingBasicProvenanceMetadataIssue",
    "https://w3id.org/foops/test/OM5.2": "MissingDetailedProvenanceMetadataIssue",
    "https://w3id.org/foops/test/PURL1": "NonPersistentURIIssue",
    "https://w3id.org/foops/test/RDF1": "NoRDFSerialisationIssue",
    "https://w3id.org/foops/test/URI1": "OntologyURINotResolvableIssue",
    "https://w3id.org/foops/test/URI2": "InconsistentOntologyIDIssue",
    "https://w3id.org/foops/test/VER1": "MissingDistinctVersionIRIIssue",
    "https://w3id.org/foops/test/VER2": "VersionIRINotResolvableIssue",
    "https://w3id.org/foops/test/VOC1": "NoMetadataVocabularyReuseIssue",
    "https://w3id.org/foops/test/VOC2": "NoVocabularyReuseIssue",
    "https://w3id.org/foops/test/VOC3": "TermWithNoLabelIssue",
    "https://w3id.org/foops/test/VOC4": "TermWithNoDefinitionIssue",
}


def read_tool_output(path):
    """Reads the output of the tool and yields one record per value.

    Each record is a dict with:
      metric       identifier of the metric in the tool (a key of METRICS)
      value        the raw value, as the raw scale of the metric expects it: a number for
                   cardinal scales; the rank (or label or IRI) of the category for ordinal and
                   nominal scales. None or NaN: the record is skipped and reported.
      subject      IRI of the evaluated entity (the resource, or one of its terms)
      subject_type IRI of its type (default SUBJECT_TYPE)
      document     IRI of the evaluated document, preferably its version IRI (optional)
      issue        True if the tool reports a problem for this record (optional)
      message      text of the problem or explanation (optional)
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    ontology = data["ontology_URI"]
    for check in data["checks"]:
        total = check["total_tests_run"]
        yield {
            "metric": check["id"],
            "value": check["total_passed_tests"] / total if total else None,
            "subject": ontology,
            "document": ontology,
            "issue": check["status"] == "error",
            "message": check.get("explanation"),
        }
# =============================================================== end of CONFIGURATION


class ModuleInfo:
    """Metrics, raw scales, ranking functions and issue types defined in a module."""

    def __init__(self, source):
        self.g = Graph()
        try:
            self.g.parse(source, format="xml")
        except Exception:
            self.g.parse(source)

    def scale_of(self, metric):
        for b in self.g.objects(metric, RDFS.subClassOf):
            if self.g.value(b, OWL.onProperty) == QM.hasScale and self.g.value(b, OWL.hasValue) is not None:
                return self.g.value(b, OWL.hasValue)
        return None

    def ranking_of(self, scale):
        return self.g.value(scale, QM.hasRankigFunction)

    def is_class(self, iri):
        return (iri, RDF.type, OWL.Class) in self.g

    def has_agent(self, iri):
        return (iri, RDF.type, PROV.SoftwareAgent) in self.g


def build_observations(records, module, timestamp):
    observations, problems, skipped = [], [], []
    cache = {}
    for r in records:
        tool_id = r["metric"]
        if tool_id not in METRICS:
            problems.append(f"the tool reports '{tool_id}', which is not in METRICS")
            continue
        value = r.get("value")
        if value is None or (isinstance(value, float) and value != value):
            skipped.append(f"{tool_id} on {r.get('subject')}: no numeric value")
            continue
        metric = URIRef(MODULE_NS + METRICS[tool_id])
        if metric not in cache:
            scale = module.scale_of(metric)
            cache[metric] = (scale, module.ranking_of(scale) if scale is not None else None)
            if not module.is_class(metric):
                problems.append(f"{metric} is not a class of the module")
            elif scale is None:
                problems.append(f"{metric} has no qm:hasScale value restriction in the module")
            elif cache[metric][1] is None:
                problems.append(f"the scale {scale} has no qm:hasRankigFunction in the module")
        scale, ranking = cache[metric]
        if scale is None or ranking is None:
            continue
        obs = {
            "featureOfInterestIRI": r["subject"],
            "featureOfInterestTypeIRI": r.get("subject_type", SUBJECT_TYPE),
            "metricUsedIRI": str(metric),
            "scaleIRI": str(scale),
            "scaleTypeIRI": str(OQUO.RawScale),
            "rankingFunctionIRI": str(ranking),
            "value": value,
            "timestamp": timestamp,
            "agentIRI": AGENT_IRI,
            "agentTypeIRI": str(PROV.SoftwareAgent),
            "agentVersion": TOOL_VERSION,
        }
        if r.get("document"):
            obs["sourceDocumentIRI"] = r["document"]
            obs["sourceDocumentTypeIRI"] = r.get("document_type", SUBJECT_TYPE)
        if r.get("message") and not r.get("issue"):
            obs["details"] = [r["message"]]
        if r.get("issue"):
            if tool_id not in ISSUES:
                problems.append(f"'{tool_id}' reports an issue, but it is not in ISSUES")
            else:
                issue_type = URIRef(MODULE_NS + ISSUES[tool_id])
                if not module.is_class(issue_type):
                    problems.append(f"{issue_type} is not a class of the module")
                issue = {"issueType": str(issue_type), "hostAsset": r["subject"]}
                if r.get("message"):
                    issue["message"] = r["message"]
                obs["issues"] = [issue]
        observations.append(obs)
    if not module.has_agent(URIRef(AGENT_IRI)):
        problems.append(f"{AGENT_IRI} is not a prov:SoftwareAgent of the module")
    return observations, sorted(set(problems)), skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool_output")
    ap.add_argument("--module", required=True, help="file or URL of the framework module")
    ap.add_argument("--module-iri", default=MODULE_IRI)
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT, help="base URL of oquo-instance-creator-endpoint")
    ap.add_argument("--data-namespace", help="namespace of the generated instances (use your own to publish)")
    ap.add_argument("-o", "--out", help="output Turtle file")
    ap.add_argument("--observations", help="also write the observations sent, as JSON")
    ap.add_argument("--no-model", action="store_true", help="use /toOquoObservation (no module, no conversions)")
    ap.add_argument("--dry-run", action="store_true", help="do not call the service")
    args = ap.parse_args()

    module = ModuleInfo(args.module)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")  # one timestamp per run
    observations, problems, skipped = build_observations(read_tool_output(args.tool_output), module, timestamp)
    for s in skipped:
        print("SKIPPED:", s, file=sys.stderr)
    if problems:
        for p in problems:
            print("ERROR:", p, file=sys.stderr)
        sys.exit("fix METRICS, ISSUES or AGENT_IRI (or the module) before converting")
    print(f"{len(observations)} observations built ({len(skipped)} skipped)", file=sys.stderr)
    if args.observations:
        with open(args.observations, "w", encoding="utf-8") as f:
            json.dump({"observationsInfoDTO": observations}, f, indent=2)
    if args.dry_run:
        return
    if not args.out:
        sys.exit("give the output file with -o")

    import requests
    base = args.endpoint if args.endpoint.endswith("/") else args.endpoint + "/"
    params = {}
    if args.data_namespace:
        params["dataNamespace"] = args.data_namespace
    if args.no_model:
        url = base + "toOquoObservation"
    else:
        url = base + "toOquoModel"
        params["ontologyIRI"] = args.module_iri
    resp = requests.post(url, params=params, json={"observationsInfoDTO": observations}, timeout=600)
    if resp.status_code != 200:
        sys.exit(f"{url} returned {resp.status_code}: {resp.text[:500]}")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(resp.text)
    print(f"OQUO-compliant RDF written to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
