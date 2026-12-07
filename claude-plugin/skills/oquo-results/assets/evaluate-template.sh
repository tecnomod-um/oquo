#!/usr/bin/env bash
# Evaluates a resource with <TOOL> and converts the results into OQUO-compliant RDF,
# with the <TOOL> module and the values converted to the scale of its quality model.
#
# Usage: ./evaluate.sh [IRI of the evaluated resource]
#   By default, DEFAULT_RESOURCE (use a version IRI).
#
# Outputs:
#   source_results/<tool>_results.<ext>      output of <TOOL>, as produced
#   source_results/environment.txt           versions used and checksum of the resource
#   oquo_compliant_results/oquo_model.ttl    OQUO-compliant RDF, self-contained
#
# Adapt the three marked blocks: the configuration, how the tool is run, and how its
# output is converted (with a converter and /toOquoModel, or with /applyModel if the tool
# already writes OQUO RDF).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---------------------------------------------------------------- configuration (adapt)
DEFAULT_RESOURCE="https://purl.org/oquo-core/v2.2.2"
MODULE_IRI="https://purl.org/oquo-<tool>"
TOOL_VERSION="<exact version or commit>"
TOOL_OUTPUT_NAME="<tool>_results.json"
# Base URL of oquo-instance-creator-endpoint: the public instance, or a local one
ENDPOINT="${ENDPOINT:-https://semantics.inf.um.es/oquo-instance-creator/}"
# Namespace of the generated instances; use your own to publish the results
DATA_NAMESPACE="${DATA_NAMESPACE:-https://purl.org/oquo-data/}"
# ----------------------------------------------------------------

RESOURCE_IRI="${1:-$DEFAULT_RESOURCE}"
SOURCE_RESULTS="$HERE/source_results"
OQUO_RESULTS="$HERE/oquo_compliant_results"
TOOL_OUTPUT="$SOURCE_RESULTS/$TOOL_OUTPUT_NAME"
mkdir -p "$SOURCE_RESULTS" "$OQUO_RESULTS"

# Fail early if the endpoint is not reachable, before a long evaluation
if ! curl -fsS -o /dev/null -X POST "${ENDPOINT%/}/toOquoObservation" \
        -H "Content-Type: application/json" -d '{"observationsInfoDTO": []}'; then
  echo "[!] oquo-instance-creator-endpoint is not reachable at $ENDPOINT" >&2
  exit 1
fi

# Temporary copy of the evaluated resource, to record its checksum (and for tools that
# do not accept IRIs)
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
RESOURCE_FILE="$TMP_DIR/resource"
echo "[+] Downloading $RESOURCE_IRI"
curl -fsSL -H "Accept: application/rdf+xml, text/turtle;q=0.9, */*;q=0.5" "$RESOURCE_IRI" -o "$RESOURCE_FILE"

# ---------------------------------------------------------------- run the tool (adapt)
echo "[+] Evaluating $RESOURCE_IRI with <TOOL> $TOOL_VERSION"
# Examples:
#   a REST service:  curl -fsS -X POST "http://localhost:8002/assessOntology" \
#                         -H "Content-Type: application/json" \
#                         -d "{\"ontologyUri\": \"$RESOURCE_IRI\"}" -o "$TOOL_OUTPUT"
#   a jar:           java -jar "$HERE/<tool>-$TOOL_VERSION.jar" --input "$RESOURCE_FILE" --output "$TOOL_OUTPUT"
echo "[!] Replace this block with the command that runs the tool" >&2; exit 1
# ----------------------------------------------------------------

# ---------------------------------------------------------------- convert (adapt)
echo "[+] Converting the results into OQUO-compliant RDF"
# A) The tool writes JSON, CSV…: a converter that calls /toOquoModel
python3 "$HERE/convert_to_oquo.py" "$TOOL_OUTPUT" \
        --module "$MODULE_IRI" --module-iri "$MODULE_IRI" \
        --endpoint "$ENDPOINT" --data-namespace "$DATA_NAMESPACE" \
        -o "$OQUO_RESULTS/oquo_model.ttl"
# B) The tool already writes OQUO RDF: add the module and the converted values
#   curl -fsS -X POST "${ENDPOINT%/}/applyModel" \
#        --url-query "ontologyIRI=$MODULE_IRI" --url-query "dataNamespace=$DATA_NAMESPACE" \
#        -H "Content-Type: text/turtle" --data-binary @"$TOOL_OUTPUT" \
#        -o "$OQUO_RESULTS/oquo_model.ttl"
# ----------------------------------------------------------------
echo "[+] OQUO-compliant results saved in $OQUO_RESULTS/oquo_model.ttl"

{
  echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "resource: $RESOURCE_IRI"
  echo "resource sha256: $(sha256sum "$RESOURCE_FILE" | cut -d' ' -f1)"
  echo "tool: <TOOL> $TOOL_VERSION"
  echo "OQUO module: $MODULE_IRI"
  echo "endpoint: $ENDPOINT"
} >"$SOURCE_RESULTS/environment.txt"
echo "[+] Versions saved in $SOURCE_RESULTS/environment.txt"
