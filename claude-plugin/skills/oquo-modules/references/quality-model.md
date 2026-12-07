# Quality model module (level 2)

A quality model module imports `oquo-core` and defines two things: **what is assessed** (characteristics and subcharacteristics) and **on which scale** (the common scale). It contains no metrics, because metrics depend on the framework that computes them.

Published references (repository `tecnomod-um/oquo`, folder `ontology/quality_models/`):

- `oquo-oquare-qm.owl`: the 59 characteristics and subcharacteristics of OQuaRE, based on SQuaRE. It uses an ordinal scale of five categories.
- `oquo-fair-qm.owl`: the FAIR principles. It has 4 characteristics (F, A, I, R) and 15 subcharacteristics (F1–F4, A1, A1.1, A1.2, A2, I1–I3, R1, R1.1–R1.3). It uses a percentage scale from 0 to 100.

## Prefixes

```turtle
@prefix owl:    <http://www.w3.org/2002/07/owl#> .
@prefix rdfs:   <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:    <http://www.w3.org/2001/XMLSchema#> .
@prefix qm:     <http://purl.org/net/QualityModel#> .
@prefix om:     <http://www.wurvoc.org/vocabularies/om-1.8/> .
@prefix oquo:   <https://purl.org/oquo#> .
@prefix obo:    <http://purl.obolibrary.org/obo/> .
@prefix dc:     <http://purl.org/dc/elements/1.1/> .
@prefix dcterms:<http://purl.org/dc/terms/> .
@prefix vann:   <http://purl.org/vocab/vann/> .
@prefix foaf:   <http://xmlns.com/foaf/0.1/> .
@prefix schema: <http://schema.org/> .
@prefix crop:   <http://www.cropontology.org/rdf/> .   # crop:acronym, as in the published modules
```

All the entities of the core use the namespace `https://purl.org/oquo#`, even though the ontology is called `https://purl.org/oquo-core`.

## Characteristics

- **IRI**: `<prefix>:<Name>Characteristic`. Dots in the name become underscores: `A1.1` becomes `A1_1Characteristic`.
- **Hierarchy**: every characteristic is a direct subclass of `qm:QualityCharacteristic`. The characteristic–subcharacteristic relation is **not** expressed with `rdfs:subClassOf`, but with restrictions on `qm:hasSubCharacteristic`.
- **Restrictions** of a characteristic with subcharacteristics:
  - one `qm:hasSubCharacteristic some <Sub>` per subcharacteristic;
  - a closure `qm:hasSubCharacteristic only (<Sub1> or <Sub2> …)`.
- **Disjointness**: a single `owl:AllDisjointClasses` with all the characteristics of the model.
- **Annotations** of each characteristic:
  - `rdfs:label`, following the pattern of the family ("FAIR A1.1 open, free and universally implementable protocol characteristic");
  - `obo:IAO_0000115`: the full definition. In `oquo-fair-qm` it starts with "Degree to which…", is phrased as a degree of compliance of the evaluated resource, explains the case of an ontology and, if there are subcharacteristics, ends by naming the ones that refine it;
  - `rdfs:comment`: a one-line version of the definition;
  - `crop:acronym`: the original code ("A1.1", "F", "R1.2");
  - `obo:IAO_0000119`: where the definition was taken from (a citation or the URL of the original page of the principle or characteristic);
  - `dc:source`: the publication that defines the characteristic (a DOI).

A real example from `oquo-fair-qm`, simplified:

```turtle
oquo-fair-qm:A1Characteristic a owl:Class ;
    rdfs:subClassOf qm:QualityCharacteristic ,
        [ a owl:Restriction ; owl:onProperty qm:hasSubCharacteristic ;
          owl:someValuesFrom oquo-fair-qm:A1_1Characteristic ] ,
        [ a owl:Restriction ; owl:onProperty qm:hasSubCharacteristic ;
          owl:someValuesFrom oquo-fair-qm:A1_2Characteristic ] ,
        [ a owl:Restriction ; owl:onProperty qm:hasSubCharacteristic ;
          owl:allValuesFrom [ a owl:Class ;
              owl:unionOf ( oquo-fair-qm:A1_1Characteristic oquo-fair-qm:A1_2Characteristic ) ] ] ;
    rdfs:label "FAIR A1 retrievable by identifier through standardised protocol characteristic"@en ;
    rdfs:comment "Degree to which the resource and its metadata are retrievable by their identifier through a standardised protocol."@en ;
    obo:IAO_0000115 "Degree to which the resource and its metadata can be obtained from their identifier by means of a standardised communication protocol, without requiring specialised or proprietary tools. For an ontology, this usually means that its IRI and its entity IRIs are dereferenceable over HTTP(S) […]. It is refined by the subcharacteristics A1.1 and A1.2."@en ;
    obo:IAO_0000119 "GO FAIR Foundation, https://www.gofair.foundation/a1"@en ;
    dc:source <https://doi.org/10.1038/sdata.2016.18> ;
    crop:acronym "A1" .
```

If the original source has a licence that requires attribution (for example, CC BY), say so in the header with `obo:IAO_0000116` (editor note) and explain how the definitions were adapted.

## Common scale

The common scale is shared by all the frameworks of the model: each one converts the values of its metrics to it. It must satisfy the OQUO SHACL shapes (`oquo:MeasurementScaleShape` and, if it is ordinal, `oquo:OrdinalScaleShape`): exactly one `qm:hasRankigFunction` (`qm:HigherBest` or `qm:LowerBest`), at least one `rdfs:label` and a definition, and, if it is ordinal, at least two `om:element`.

### Cardinal scale (example from `oquo-fair-qm`)

```turtle
oquo-fair-qm:PercentageScale a owl:NamedIndividual , om:Ratio_scale ;
    rdfs:label "FAIR percentage scale"@en ;
    rdfs:comment "Percentage scale (0-100) of degree of compliance with the FAIR principles."@en ;
    obo:IAO_0000115 "Ratio scale used by the FAIR quality model to express the degree of compliance of an evaluated resource with a FAIR principle or sub-principle, as a percentage ranging from 0 (no compliance at all) to 100 (full compliance). […] The raw values of the metrics of a framework integrated with this quality model must be converted to this scale before being aggregated into subcharacteristics and characteristics."@en ;
    obo:IAO_0000112 "A value of 75 for the FAIR findable characteristic means that the evaluated resource fulfils 75% of what the findability principle requires."@en ;
    qm:hasLowerBoundary 0.0 ;
    qm:hasUpperBoundary 100.0 ;
    qm:hasRankigFunction qm:HigherBest .
```

### Ordinal scale (example from `oquo-oquare-qm`)

```turtle
oquo-oquare-qm:OquareFiveCategoriesScale a owl:NamedIndividual , om:Ordinal_scale ;
    rdfs:label "oquare five categories scale" ;
    obo:IAO_0000115 "Scale used by OQuaRE, consisting in five categories from 1 to 5, meaning not acceptable, insufficient, minimally acceptable, acceptable, and exceeds requirements, respectively." ;
    qm:hasRankigFunction qm:HigherBest ;
    om:element oquo-oquare-qm:OquareCategory1 , oquo-oquare-qm:OquareCategory2 ,
        oquo-oquare-qm:OquareCategory3 , oquo-oquare-qm:OquareCategory4 ,
        oquo-oquare-qm:OquareCategory5 .

oquo-oquare-qm:OquareCategory3 a owl:NamedIndividual , oquo-oquare-qm:OquareFiveCategoriesCategory ;
    rdfs:label "oquare category 3" ;
    obo:IAO_0000115 "Minimally acceptable" ;
    om:rank 3 .
```

In a new model, declare the class of the categories as a subclass of `qm:OrdinalScaleItem`, as `oquo-ofaire:CreditLevel` does. The mappings of ordinal conversions require the category to be a `qm:OrdinalScaleItem` (see `framework-module.md`). The `om:rank` is the numeric code that the converted values will have (`eval:hasLiteralValue`), and it is the one used for aggregation.

**Aggregation.** OQuaRE computes the score of a characteristic as the mean of the converted values of the metrics that measure it. When a metric measures the characteristic negatively, its value is inverted on the common scale before averaging (`6 − v` on the five-category scale). If the new model allows negative associations, state in the definition of the scale how a value is inverted; on a percentage scale, for example, it would be `100 − v`. Otherwise, users will not know how to aggregate.

## Checklist

- [ ] The header is complete (see `metadata.md`) and imports `https://purl.org/oquo-core/vX.Y.Z`.
- [ ] All the characteristics and subcharacteristics of the source are there, and none more. Count them and compare with the source.
- [ ] Every characteristic with subcharacteristics has its `some` restrictions and its `only` closure.
- [ ] There is one `owl:AllDisjointClasses` with all the characteristics.
- [ ] Every characteristic has a label, definition, comment, acronym, `obo:IAO_0000119` and `dc:source`.
- [ ] The common scale has a label, definition, example, ranking function and, depending on its type, bounds or categories with `om:rank`.
- [ ] `scripts/validate_module.py` reports no errors.
