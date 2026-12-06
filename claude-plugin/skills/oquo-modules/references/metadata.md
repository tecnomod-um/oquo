# Metadata conventions

All OQUO modules follow the same conventions (section "Metadata conventions" of the OQUO README). They are annotations, so they do not affect reasoning. Use **IRIs whenever possible** (DOI, ORCID, URL), so that machines can resolve them.

## Ontology header

```turtle
<https://purl.org/NAME> a owl:Ontology ;
    owl:versionIRI <https://purl.org/NAME/v1.0.0> ;
    owl:imports <https://purl.org/UPPER-LEVEL/vX.Y.Z> ;        # always the version IRI
    dc:title "OQUO … module"@en ;                              # or "OQUO … quality model"
    dc:description "…"@en ;                                     # what it contains and how it is modelled
    dc:creator <https://orcid.org/…> ;                          # who built the module
    dc:contributor <https://orcid.org/…> ;
    dc:publisher "Institution" ;
    dc:source <https://doi.org/…> ;                             # publication of the model or framework
    dcterms:created "YYYY-MM-DD"^^xsd:date ;
    dcterms:license <https://…> ;
    vann:preferredNamespacePrefix "NAME" ;
    vann:preferredNamespaceUri "https://purl.org/NAME#" ;
    schema:codeRepository <https://github.com/…> ;             # where the module is maintained
    foaf:homepage <https://…> ;                                 # page of the model or framework
    rdfs:seeAlso <https://…> ;
    obo:IAO_0000116 "…"@en .                                    # editor note: origin of definitions, licences, conversion criteria
```

- **`dc:description`** explains the modelling, not just the contents. In `oquo-foops`, for example: each FOOPS! check is represented as a metric linked to the FAIR principle it assesses, its raw value is the ratio of passed tests, and there is one issue per failed check and another per affected term.
- **`dc:source`** in the header points to the publication of the model or framework, not to the OQUO paper. If the framework is not yours, it points to its publication.
- **`obo:IAO_0000116`** is used when definitions were adapted from a licensed source (for example, CC BY 4.0), when there is a systematic correspondence with the framework's IRIs (FOOPS! replaces `/test/` with `/metric/`), and to explain the origin of the thresholds.
- **The licence** is declared with `dcterms:license`. The OQUO core modules use Apache 2.0. Framework modules can use the framework's licence (HURON uses GPL-3.0 and FOOPS!, CC BY 4.0).

## Element annotations

| Metadata | Property | Value | Where |
|---|---|---|---|
| Source publication | `dc:source` | IRI (DOI) | Every characteristic, every metric and the agent. The published modules have it on all of them, even when it matches the header |
| Author | `dc:creator` | IRI (ORCID) or name | The header and the agent |
| Source of the definition | `obo:IAO_0000119` | Citation or IRI | Elements whose definition comes from elsewhere |
| Definition | `obo:IAO_0000115` | Text @en | Every element |
| Usage example | `obo:IAO_0000112` | Text @en | Common scales and, if helpful, metrics |
| Homepage | `foaf:homepage` | IRI | The header and the agent |
| Repository | `schema:codeRepository` | IRI | The header and the agent |
| Other resources | `rdfs:seeAlso` | IRI | For example, the page of the metric or test in the original framework |
| Acronym | `crop:acronym` (`http://www.cropontology.org/rdf/acronym`) | Literal | Characteristics and metrics with their own code |

## What is not annotated

The provenance of **results** (who or what ran an evaluation, which data it used and what it generated) is not annotated in the modules. It is described in the data with PROV-O: `prov:wasAssociatedWith`, `prov:wasAttributedTo`, `prov:wasDerivedFrom`, etc. `oquo-instance-creator` generates it.
