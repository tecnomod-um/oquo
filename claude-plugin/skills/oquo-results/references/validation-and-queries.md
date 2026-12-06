# Validating and querying the results

## 1. SHACL validation

The SHACL shapes of OQUO (`SHACL/oquo-shapes.ttl` in `tecnomod-um/oquo`) check that every resource of a result has the properties it needs, with the right number of values of the right type. Use the shapes of the OQUO version that the module imports.

**Self-contained results** (from `/toOquoModel`, `/applyModel` or `createObservationsAndApplyModel`) include the module and its imports, so they can be validated on their own:

```bash
curl -fsSL https://raw.githubusercontent.com/tecnomod-um/oquo/v2.2.2/SHACL/oquo-shapes.ttl -o oquo-shapes.ttl
pyshacl --shacl oquo-shapes.ttl --format human oquo_model.ttl          # exit 0 = conforms
python3 scripts/check_results.py oquo_model.ttl --shacl oquo-shapes.ttl # the same, plus the checks below
```

**Observations only** (from `/toOquoObservation`): load the module with its imports, and apply OWL RL inference:

```bash
pyshacl --shacl oquo-shapes.ttl --ont-graph oquo-foops.owl --imports --inference owlrl --format human results.ttl
```

The `shacl_validation.sh` script of `oquo-use-cases` validates every `oquo_model.ttl` of the use cases, with a local `pyshacl` or in Docker.

A failed validation usually points to the module, not the converter. For example, a raw scale without a definition (`obo:IAO_0000115`) or without a ranking function makes every result that uses it fail. Fix the module, publish a new version and regenerate the results.

## 2. Checks

`scripts/check_results.py` runs these checks. The queries below do the same in a triple store.

**Counts per framework.** The expected figures are:

- **evaluations:** one per value returned by the tool;
- **raw values:** the same number as evaluations;
- **converted values:** one per raw value of a metric with a conversion;
- **issues:** one per problem reported.

```sparql
PREFIX eval:    <http://purl.org/net/EvaluationResult#>
PREFIX oquo:    <https://purl.org/oquo#>
PREFIX prov:    <http://www.w3.org/ns/prov#>
PREFIX dcterms: <http://purl.org/dc/terms/>

SELECT ?framework
       (COUNT(DISTINCT ?evaluation) AS ?evaluations)
       (COUNT(DISTINCT ?subject)    AS ?subjects)
       (COUNT(DISTINCT ?raw)        AS ?rawValues)
       (COUNT(DISTINCT ?converted)  AS ?convertedValues)
       (COUNT(DISTINCT ?issue)      AS ?issues)
WHERE {
  ?evaluation a eval:Evaluation ;
              eval:evaluatedSubject ?subject ;
              eval:producedQualityValue ?raw ;          # only the value returned by the tool
              prov:wasAssociatedWith ?agent .
  OPTIONAL { ?agent dcterms:isVersionOf ?base }
  BIND (COALESCE(?base, ?agent) AS ?framework)
  OPTIONAL { ?converted prov:wasDerivedFrom ?raw }      # converted values point back to the raw one
  OPTIONAL { ?evaluation oquo:hasDetectedIssue ?issue }
}
GROUP BY ?framework
```

Converted values are **not** linked with `eval:producedQualityValue`, which only links the value the tool returned. A converted value points to that raw value with `prov:wasDerivedFrom`, and to the evaluation with `eval:obtainedFrom`. A query that looks for converted values through `eval:producedQualityValue` finds none.

**Raw values without a converted value**, and the reason:

```sparql
PREFIX eval: <http://purl.org/net/EvaluationResult#>
PREFIX oboe: <http://ecoinformatics.org/oboe/oboe.1.2/oboe-core.owl#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX oquo: <https://purl.org/oquo#>

SELECT ?metric ?value (IF(BOUND(?conversion), "outside the mappings", "no conversion") AS ?reason)
WHERE {
  ?evaluation eval:producedQualityValue ?raw .
  ?raw eval:hasLiteralValue ?value ;
       eval:isMeasuredOnScale ?scale ;
       eval:forMeasure ?measurement .
  ?measurement a ?metric .
  FILTER (?metric != oboe:Measurement)
  FILTER NOT EXISTS { ?converted prov:wasDerivedFrom ?raw }
  OPTIONAL { ?conversion oquo:hasInputScale ?scale }
}
ORDER BY ?metric
```

- **"no conversion":** the module has no conversion for that scale. This is correct only for informative metrics.
- **"outside the mappings":** there is a conversion, but the value falls in none of its intervals or categories. Either the thresholds of the module have a gap (fix the module so that the intervals cover the whole possible range, with `INF` as the upper end if there is no maximum), or the value is NaN or has the wrong form for the scale (fix the converter).

## 3. Characteristic scores

OQuaRE computes the score of a characteristic as the mean of the converted values of the metrics that measure it. Values of metrics that measure the characteristic **negatively** are inverted on the common scale: (min + max) − v, which is 6 − v on the five-category OQuaRE scale and 100 − v on the FAIR percentage scale. Computed per framework, the score lets you compare frameworks. Computed over all the frameworks of a quality model together, it combines them into one assessment.

```sparql
PREFIX eval:    <http://purl.org/net/EvaluationResult#>
PREFIX oquo:    <https://purl.org/oquo#>
PREFIX prov:    <http://www.w3.org/ns/prov#>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX owl:     <http://www.w3.org/2002/07/owl#>
PREFIX rdfs:    <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:     <http://www.w3.org/2001/XMLSchema#>

SELECT ?characteristic ?framework (AVG(?score) AS ?average) (COUNT(?score) AS ?n)
WHERE {
  ?evaluation eval:evaluatedSubject ?subject .
  ?subject a owl:Ontology .                       # one level only: the whole resource (void:Dataset for a KG)
  ?qv eval:obtainedFrom ?evaluation ;
      prov:wasDerivedFrom ?raw ;                  # converted values only
      eval:hasLiteralValue ?value ;
      eval:forMeasure ?measurement ;
      prov:wasAttributedTo ?agent .
  OPTIONAL { ?agent dcterms:isVersionOf ?base }
  BIND (COALESCE(?base, ?agent) AS ?framework)
  ?measurement a ?metric .
  ?metric rdfs:subClassOf [ owl:onProperty ?association ;
                            owl:someValuesFrom ?characteristic ] .
  VALUES ?association { oquo:measuresCharacteristicPositively
                        oquo:measuresCharacteristicNegatively }
  # Negative associations are inverted on the common scale: (min + max) - v.
  # 6 - v on the five-category OQuaRE scale; 100 - v on the FAIR percentage scale.
  BIND (IF(?association = oquo:measuresCharacteristicNegatively,
           6 - xsd:decimal(?value), xsd:decimal(?value)) AS ?score)
}
GROUP BY ?characteristic ?framework
ORDER BY ?characteristic ?framework
```

- Change `6 -` to match the common scale of the quality model.
- **One level at a time.** Tools that evaluate each term as well as the whole resource (such as HURON) produce values at both levels. The `?subject a owl:Ontology` line keeps only the resource-level values. Without it, the per-term values dominate the means. For a knowledge graph, use its type (for example, `void:Dataset`).
- `?n` counts the metric–characteristic associations averaged, not the distinct metrics.
- To combine frameworks, remove `?framework` from the `SELECT` and the `GROUP BY`. Each metric has the same weight, so the framework with more metrics for a characteristic weighs more.
- `scripts/check_results.py --scores [--subject-type IRI]` computes the same scores, and reads the inversion from the scale itself.

## 4. Troubleshooting

| Symptom | Likely cause | Where to fix it |
|---|---|---|
| A metric or issue type is reported as undefined | Wrong IRI in the converter's mapping, or the module was not applied | Converter |
| No converted values at all | `/toOquoObservation` was used, or the `scaleIRI` of the observations is not the input scale of the conversions | Converter |
| Some values are not converted | Gaps in the thresholds, NaN, or the wrong value form (a percentage for a 0–1 ratio, a label for a rank) | Module, or converter |
| Converted values look inverted (good results score low) | The ranking function or the order of the thresholds in the module is wrong | Module |
| The evaluated graph is typed `owl:Ontology` | Old library or endpoint (before 0.0.10 / 0.0.7) with `sourceDocumentIRI` | Upgrade, or leave out `sourceDocumentIRI` |
| Two runs give different IRIs | Expected: IRIs are random UUIDs | — |
| Results still embed an old module | They were generated before the new version was published | Regenerate |
| The scores of a framework are far from what the tool reports | Per-term and resource-level values mixed, or negative associations not inverted | Query |
