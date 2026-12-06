# Filling an observation

One observation is one value of one metric for one entity. The same JSON structure is used by the REST service (in `observationsInfoDTO`) and by the library (`ObservationInfoDTO`).

## Fields

| Field | How to fill it |
|---|---|
| `featureOfInterestIRI` | **Required.** The entity the value is about: the whole resource for resource-level metrics, or a term (class, property, individual) for per-entity metrics. Never a blank node. Skip per-entity values whose entity has no IRI, and report them |
| `featureOfInterestTypeIRI` | **Required.** Its type: `owl:Ontology`, `owl:Class`, `owl:ObjectProperty`, `owl:DatatypeProperty`, `owl:NamedIndividual`; `void:Dataset` (`http://rdfs.org/ns/void#Dataset`) for a knowledge graph. Use the most specific type that is true. Do not type a knowledge graph as an ontology |
| `metricUsedIRI` | **Required.** The metric class of the module, taken from an explicit mapping of the tool's identifiers |
| `scaleIRI` | **Required.** The raw scale of that metric in the module (its `qm:hasScale value` restriction). The conversions are found through this IRI, so a wrong one means no converted value |
| `scaleTypeIRI` | **Required.** `https://purl.org/oquo#RawScale` for the values the tool returns |
| `rankingFunctionIRI` | **Required.** The ranking function of that raw scale in the module (`qm:HigherBest` or `qm:LowerBest`). It must match the module |
| `value` | **Required.** See the next section |
| `timestamp` | **Required.** When the evaluation ran, in ISO 8601 with a time zone (`2026-12-06T17:56:48+00:00`). Use one timestamp for the whole run, so that all its values can be grouped |
| `sourceDocumentIRI` | The evaluated document. Use its **version IRI** if it has one (`https://purl.org/oquo-core/v2.2.2`), so that evaluations of different versions can be told apart. For per-entity metrics, this is the document that contains the entity |
| `sourceDocumentTypeIRI` | The type of the document (`owl:Ontology`, `void:Dataset`…). Give it whenever you give `sourceDocumentIRI`. Before endpoint 0.0.7 and library 0.0.10, the document was always typed `owl:Ontology`; on older versions, leave out `sourceDocumentIRI` for anything that is not an ontology |
| `agentIRI` | The software agent defined in the module (`…#<framework>-software-agent`) |
| `agentTypeIRI` | `http://www.w3.org/ns/prov#SoftwareAgent` |
| `agentVersion` | The exact version of the tool that ran (a release number, or a commit hash if there are no releases). The service creates one agent per version, linked to the module's agent with `dcterms:isVersionOf` |
| `details` | Free text, stored as `rdfs:comment` on the value. For example, the tool's explanation of the result |
| `issues` | The problems the tool reports for this value (see below) |
| `configurationDataList` | The settings the tool ran with, if they change the results: `configurationIRI` (the same IRI for every observation that shares the configuration) and `serializedConfiguration` (plain text) |

## The value, by type of raw scale

| Raw scale in the module | What to send | Example |
|---|---|---|
| Cardinal (`om:Ratio_scale`, `om:Interval_scale`) | A number, exactly as defined in the metric's definition (a ratio 0–1 is not a percentage 0–100) | FOOPS!: `total_passed_tests / total_tests_run` |
| Ordinal | The `om:rank` of the category, its label, or its IRI | O'FAIRe: the number of credits, which is the rank of the category |
| Nominal | The label of the category or its IRI | OQuaRE-KG: `"true"` / `"false"`, the labels of the categories of its boolean scales |

- **Values that cannot be computed** (empty, NaN, "N/A"): leave them out and report them. NaN can be sent if the metric's definition explains when it happens (as with HURON's *systematic naming*), but it will not be converted.
- **Derived values:** if the tool reports something that is not the metric's raw value (a set, a list), compute the raw value as the module defines it. For example, OQuaRE-KG reports the set of serialisation formats, and its metric is the number of formats. Comment the rule in the converter.
- **Do not normalise, clamp or invert values in the converter.** Conversions and polarity belong to the module.

## Issues

| Field | How to fill it |
|---|---|
| `issueType` | **Required.** An issue class of the module (explicit mapping from the tool's check or problem). The generic severities of the core (`oquo:CriticalIssue`, `oquo:MajorIssue`, `oquo:MinorIssue`, `oquo:InfoIssue`) are a fallback only |
| `message` | The tool's text for the problem |
| `hostAsset` | **Always give it**: the entity where the problem is (usually the feature of interest). Without it, the issue is not linked to any entity |
| `causativeAsset` | The entity that causes the problem, if it is a different one |

Report an issue only when the tool reports a problem. A low value is not an issue by itself.

## Example (FOOPS!, one check)

```json
{
  "featureOfInterestIRI": "https://purl.org/oquo-core",
  "featureOfInterestTypeIRI": "http://www.w3.org/2002/07/owl#Ontology",
  "sourceDocumentIRI": "https://purl.org/oquo-core",
  "sourceDocumentTypeIRI": "http://www.w3.org/2002/07/owl#Ontology",
  "metricUsedIRI": "https://purl.org/oquo-foops#LicenseAvailableMetric",
  "scaleIRI": "https://purl.org/oquo-foops#LicenseAvailableMetricScale",
  "scaleTypeIRI": "https://purl.org/oquo#RawScale",
  "rankingFunctionIRI": "http://purl.org/net/QualityModel#HigherBest",
  "value": 0.0,
  "timestamp": "2026-12-06T17:56:48+00:00",
  "agentIRI": "https://purl.org/oquo-foops#foops-software-agent",
  "agentTypeIRI": "http://www.w3.org/ns/prov#SoftwareAgent",
  "agentVersion": "0.4.0",
  "issues": [
    {
      "issueType": "https://purl.org/oquo-foops#NoLicenseIssue",
      "message": "License not found",
      "hostAsset": "https://purl.org/oquo-core"
    }
  ]
}
```
