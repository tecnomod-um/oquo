# Framework module (level 3)

A framework module imports **one** quality model (by its version IRI) and describes everything needed to interpret the results of a tool: its metrics, which characteristics each one measures, on which scale it reports its values, how those values are converted to the common scale, which problems it detects and which software runs it.

Published references:

| Module | Where | Why look at it |
|---|---|---|
| `oquo-huron` | `tecnomod-um/huron`, `ontology/oquo-huron.owl` | The most complete one: per-entity metrics, many issue types and cardinal-to-ordinal conversions with intervals |
| `oquo-oquare` | `tecnomod-um/oquare`, `oquare_ontology/oquo-oquare.owl` | Structural metrics with positive and negative associations |
| `oquo-foops` | `tecnomod-um/oquo-use-cases`, `FAIR/FOOPS/oquo_module/` | Cardinal-to-cardinal conversion (ratio × 100) and links to the framework's IRIs |
| `oquo-ofaire` | `tecnomod-um/oquo-use-cases`, `FAIR/OFAIRE/oquo_module/` | Ordinal raw scales (credits) and ordinal-to-cardinal conversion |

## Names

The IRIs of the FAIR modules follow this pattern:

| Entity | IRI | `rdfs:label` |
|---|---|---|
| Metric | `<p>:<Name>Metric` | "basic provenance metadata metric"@en |
| Raw scale | `<p>:<Name>MetricScale` | "basic provenance metadata metric scale"@en |
| Conversion | `<p>:<Name>MetricScaleTo<CommonScale>Conversion` | "… metric scale to FAIR percentage scale conversion"@en |
| Point mapping | `<p>:<Name>MetricScaleTo<CommonScale>Mapping` (with a suffix if there are several) | "mapping [0.0..1.0] -> 100 * x + 0"@en |
| Interval | `<p>:<Name>…Interval…` | "interval [0.1..0.4)" |
| Root issue class | `<p>:<Framework>Issue` | "FOOPS! issue"@en |
| Agent | `<p>:<framework>-software-agent` | "foops software agent" |

`oquo-huron` uses UUID-based IRIs for conversions, mappings and intervals (`:scaleConversion-0d1b…`), because `oquo-scale-conversion-creator` generates them. Both styles are valid. What matters is that metrics, scales, issues and the agent have readable and stable IRIs, because those are the ones the tool will use when it generates results. **Fix them before touching the framework's code.**

## Metric

```turtle
oquo-foops:BasicProvenanceMetadataMetric a owl:Class ;
    rdfs:subClassOf qm:DerivedMeasure ,
        [ a owl:Restriction ; owl:onProperty qm:hasScale ;
          owl:hasValue oquo-foops:BasicProvenanceMetadataMetricScale ] ,
        [ a owl:Restriction ; owl:onProperty oquo:measuresCharacteristicPositively ;
          owl:someValuesFrom oquo-fair-qm:R1_2Characteristic ] ,
        [ a owl:Restriction ; owl:onProperty oquo:measuresCharacteristicPositively ;
          owl:allValuesFrom oquo-fair-qm:R1_2Characteristic ] ;
    rdfs:label "basic provenance metadata metric"@en ;
    rdfs:comment "Whether the ontology declares basic provenance metadata (author and creation date)."@en ;
    obo:IAO_0000115 "This metric checks whether the ontology metadata include basic provenance information […]. The raw value of the metric is the ratio between the number of tests passed and the number of tests run by FOOPS! for this check (total_passed_tests / total_tests_run), so it ranges from 0 to 1 and higher values are better. It measures FAIR principle R1.2."@en ;
    obo:IAO_0000119 "FOOPS!, https://w3id.org/foops/metric/OM5.1"@en ;
    dc:source <http://ceur-ws.org/Vol-2980/paper321.pdf> ;
    rdfs:seeAlso <https://w3id.org/foops/metric/OM5.1> ;
    crop:acronym "OM5.1" .
```

- The usual superclass is `qm:DerivedMeasure`. Use `qm:BaseMeasure` if the metric is a direct count that is not computed from other measures.
- Add one `some` restriction per measured characteristic. If the metric measures several with the same polarity, the `only` closure has the union of all of them: `only (C1 or C2)`. If it uses both polarities, there is one closure per property.
- Use `oquo:measuresCharacteristicNegatively` when a higher value of the metric **worsens** the characteristic. Do not invert the values yourself or change the ranking function of the raw scale to avoid it: the inversion happens at aggregation (see `quality-model.md`).
- The definition must make the value reproducible: what is counted, what it is divided by, its range and whether higher is better. End by naming the characteristics it measures.

## Raw scale

```turtle
oquo-foops:BasicProvenanceMetadataMetricScale a owl:NamedIndividual , om:Ratio_scale , oquo:RawScale ;
    rdfs:label "basic provenance metadata metric scale"@en ;
    obo:IAO_0000115 "Raw scale of the basic provenance metadata metric: the ratio between the tests passed and the tests run by the FOOPS! check OM5.1, ranging from 0 (no test passed) to 1 (all tests passed)."@en ;
    qm:hasLowerBoundary 0.0 ;
    qm:hasUpperBoundary 1.0 ;
    qm:hasRankigFunction qm:HigherBest .
```

- There is one raw scale per metric, even if two metrics have the same range, because the scale describes the values of that metric.
- Choose the OM type as follows: `om:Ratio_scale` if zero means absence (counts, ratios, percentages); `om:Interval_scale` if it does not; `om:Ordinal_scale` for ordered levels (for example, O'FAIRe credits); `om:Nominal_scale` for unordered categories.
- If the scale is ordinal or nominal, its categories are individuals of a class of the module that is a subclass of `qm:OrdinalScaleItem`, with `om:rank` and a definition. The scale links them with `om:element`. The `om:rank` must match the value the tool returns, because that is how a raw value is matched to its category. Example from `oquo-ofaire`:

```turtle
oquo-ofaire:A1Q1MetricScale a owl:NamedIndividual , om:Ordinal_scale , oquo:RawScale ;
    rdfs:label "O'FAIRe A1Q1 metric scale"@en ;
    obo:IAO_0000115 "Raw scale of the O'FAIRe A1Q1 metric: an ordinal scale whose categories are the possible numbers of credits of the question, from 0 to 6."@en ;
    qm:hasRankigFunction qm:HigherBest ;
    om:element oquo-ofaire:A1Q1MetricScaleLevel0 , oquo-ofaire:A1Q1MetricScaleLevel3 , oquo-ofaire:A1Q1MetricScaleLevel6 .

oquo-ofaire:A1Q1MetricScaleLevel3 a owl:NamedIndividual , oquo-ofaire:CreditLevel ;
    rdfs:label "O'FAIRe A1Q1 level 3"@en ;
    obo:IAO_0000115 "The ontology provides 1 resolvable identifier."@en ;
    om:rank 3 .
```

## Scale conversions

A conversion goes **from the raw scale of a metric to the common scale of the model**. It has one `oquo:hasInputScale`, one `oquo:hasOutputScale` and one or more `oquo:hasScalePointMapping`. Its type depends on the types of the two scales. Cardinal scales are `om:Ratio_scale` and `om:Interval_scale`.

| Input → output | Conversion and mapping class | Properties of each mapping (exactly one of each) |
|---|---|---|
| cardinal → cardinal | `oquo:CardinalToCardinalScaleConversion` / `…PointMapping` | `oquo:hasInputCardinalInterval` (Interval), `oquo:hasSlope`, `oquo:hasIntercept` (double): y = slope·x + intercept |
| cardinal → ordinal | `oquo:CardinalToOrdinalScaleConversion` / `…PointMapping` | `oquo:hasInputCardinalInterval`, `oquo:hasOutputScaleCategory` (a `qm:OrdinalScaleItem`) |
| cardinal → nominal | `oquo:CardinalToNominalScaleConversion` / `…PointMapping` | `oquo:hasInputCardinalInterval`, `oquo:hasOutputScaleCategory` |
| ordinal → cardinal | `oquo:OrdinalToCardinalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory` (OrdinalScaleItem), `oquo:hasOutputCardinalValue` (double) |
| ordinal → ordinal | `oquo:OrdinalToOrdinalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory`, `oquo:hasOutputScaleCategory` |
| ordinal → nominal | `oquo:OrdinalToNominalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory`, `oquo:hasOutputScaleCategory` |
| nominal → cardinal | `oquo:NominalToCardinalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory`, `oquo:hasOutputCardinalValue` |
| nominal → ordinal | `oquo:NominalToOrdinalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory`, `oquo:hasOutputScaleCategory` |
| nominal → nominal | `oquo:NominalToNominalScaleConversion` / `…PointMapping` | `oquo:hasInputScaleCategory`, `oquo:hasOutputScaleCategory` |

Rules:

- **Cardinal input:** the intervals must cover the **whole** possible range of the raw scale, with no gaps or overlaps. Use half-open intervals `[a, b)` and close the final end if the scale has a bound: `[0.9, 1.0]`. If the scale has no upper bound, the last interval ends at `"INF"^^xsd:double` with an open end.
- **Ordinal or nominal input:** every category of the raw scale has exactly one mapping.
- **Ordinal output:** respect the ranking functions. If the raw scale is `LowerBest` and the common one is `HigherBest`, low values go to high categories.
- **Only one conversion per pair of scales.** If the thresholds change, replace the conversion; do not add another.
- **Labels:** every interval and mapping has a label that can be read without looking anything up: `"interval [0.1..0.4)"`, `"mapping [0.1..0.4) -> 2 (Insufficient)"`, `"mapping [0.0..1.0] -> 100 * x + 0"`.
- **Informative metrics:** a metric that only informs (a raw count with no clear good or bad) can have no conversion. Its values are published but not aggregated. Say so in its definition.

Cardinal-to-ordinal interval and mapping (from `oquo-huron`):

```turtle
:interval-7c1e… a owl:NamedIndividual , oquo:Interval ;
    rdfs:label "interval [0.4..0.7)" ;
    oquo:hasIntervalLowerBoundType oquo:ClosedIntervalBound ;
    oquo:hasIntervalLowerValue 0.4e0 ;
    oquo:hasIntervalUpperBoundType oquo:OpenIntervalBound ;
    oquo:hasIntervalUpperValue 0.7e0 .

:scalePointMapping-3e6d… a owl:NamedIndividual , oquo:CardinalToOrdinalScalePointMapping ;
    rdfs:label "mapping [0.4..0.7) -> 3 (Minimally acceptable)" ;
    oquo:hasInputCardinalInterval :interval-7c1e… ;
    oquo:hasOutputScaleCategory oquo-oquare-qm:OquareCategory3 .
```

An interval can be shared between conversions. For example, `oquo-foops:ClosedUnitInterval` [0, 1] is used by all 24 FOOPS! conversions.

**Generation:** `scripts/generate_conversions.py` creates the conversions, mappings and intervals from a TSV of thresholds, checks coverage and scale types, and writes Turtle ready to merge with the module. If the output is `oquo-oquare-qm:OquareFiveCategoriesScale`, there is also `oquo-scale-conversion-creator` (Java, on GitHub under `tecnomod-um`).

## Issues

```turtle
oquo-foops:FOOPSIssue a owl:Class ;
    rdfs:subClassOf oquo:IssueByNonConformity ;
    rdfs:label "FOOPS! issue"@en ;
    skos:definition "Issue of non conformity with the FAIR principles detected by FOOPS!. Each type of issue corresponds to a FOOPS! check, and issues of that type are reported when the check fails."@en .

oquo-foops:OntologyLevelFOOPSIssue a owl:Class ;
    rdfs:subClassOf oquo-foops:FOOPSIssue ;
    rdfs:label "ontology level FOOPS! issue"@en ;
    skos:definition "FOOPS! issue affecting the ontology as a whole, whose host asset is the evaluated ontology. One issue of this kind is reported for each failed FOOPS! check."@en .
```

- There is one root class per framework and, below it, one type for each problem the tool distinguishes. If a type has a clear severity, also add the corresponding severity superclass (`oquo:CriticalIssue`, `oquo:MajorIssue`, `oquo:MinorIssue` or `oquo:InfoIssue`).
- Add `oquo:hasRecommendation` with what the ontology author should do to solve it (as in `oquo-huron`).
- Use `rdfs:seeAlso` to the framework test that reports the issue, if it has an IRI.
- In the results, every issue has an `ipo:hasHostAsset`, the affected entity. Define each type so that it is clear which entity that is (the whole ontology or a specific term).

## Software agent

```turtle
oquo-foops:foops-software-agent a owl:NamedIndividual , prov:SoftwareAgent ;
    rdfs:label "foops software agent" ;
    rdfs:comment "Software that implements FOOPS! and runs its FAIR checks on ontologies."@en ;
    obo:IAO_0000115 "The software implementation of FOOPS! […]. It acts as the agent of the evaluations whose results are described with this module."@en ;
    obo:IAO_0000119 "Garijo, D., Corcho, O. and Poveda-Villalón, M. (2021). FOOPS!: An Ontology Pitfall Scanner for the FAIR Principles. […]"@en ;
    dc:creator <https://orcid.org/0000-0002-9260-0753> , <https://orcid.org/0000-0003-0454-7145> , <https://orcid.org/0000-0003-3587-0367> ;
    dc:source <http://ceur-ws.org/Vol-2980/paper321.pdf> ;
    schema:codeRepository <https://github.com/oeg-upm/fair_ontologies> ;
    foaf:homepage <https://w3id.org/foops/> ;
    rdfs:seeAlso <https://doi.org/10.5281/zenodo.14767999> .
```

- `dc:creator` lists the authors **of the framework**. If the framework is not yours, the author of the module appears only in the module header.
- No version. When results are generated, `oquo-instance-creator-endpoint` creates, from `agentVersion`, one agent per version with `schema:softwareVersion` and `dcterms:isVersionOf <general agent>`.

## How results use the module (to check that it works)

Tools generate observations with the module's IRIs: `metricUsedIRI` (the metric), `scaleIRI` (its raw scale), `scaleTypeIRI` (`oquo:RawScale`), `rankingFunctionIRI`, `agentIRI` and, for each issue, `issueType` (a class of the module) and `hostAsset`. The `POST /toOquoModel` method of `oquo-instance-creator-endpoint` also receives the PURL of the module. With it, it returns the observations, the module with its imports and the values converted to the common scale. These values have `prov:wasDerivedFrom` to the original value and, if the output is ordinal, `obo:IAO_0000136` to the category. If a metric has no conversion, no converted value appears for it. That is expected for informative metrics, but an error for the rest.

## Checklist

- [ ] The header is complete and imports the quality model by its version IRI.
- [ ] All the metrics of the framework are there. Count them and compare with the documentation or a real output.
- [ ] Every metric has a superclass, `qm:hasScale value`, associations with their closures, label, definition, comment, acronym, `dc:source` and `rdfs:seeAlso` if it exists.
- [ ] Every metric has its raw scale with an OM type, ranking function, label and definition (and bounds or categories).
- [ ] Every non-informative metric has a conversion to the common scale that covers the whole range or all the categories.
- [ ] The thresholds have a documented origin (documentation, publication, empirical analysis or an approved proposal), stated in the header (`obo:IAO_0000116`) or in the definition.
- [ ] There are issue types if the tool reports problems.
- [ ] The software agent has the authors, source, homepage and repository of the framework.
- [ ] `scripts/validate_module.py --reason` reports no errors.
