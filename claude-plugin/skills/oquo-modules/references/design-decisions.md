# Design decisions and frequent mistakes

These criteria were agreed while building the published modules. Follow them. If the user proposes something that goes against them, explain the reason before doing it.

## Architecture

- **The core is not touched.** Everything specific to a model or a framework goes in its own module. If something generic is missing from the core, it is proposed as a change to the core in a new version, not added to the module.
- **Imports use version IRIs** (`…/oquo-core/v2.2.2`), not the general IRI. That way a change in the upper level does not silently break the modules that depend on it.
- **The quality model is published first and the framework second**, because the framework imports the model's version IRI, and that IRI must resolve.
- **A framework imports a single quality model.** If a framework measures two different models, two framework modules are needed.
- **The common scale belongs to the model.** If two models use "five categories", each one defines its own.
- **When splitting or reorganising modules, nothing must be lost.** Compare the union of the new files with the original at triple level (rdflib, `to_isomorphic` and `graph_diff`, without the headers). The result must be 0 differing triples and no entity declared in two files. Then check which modules that depended on the original use entities that moved to another file, because they will need to import the new one.

## IRIs

- **Do not use the IRIs of someone else's framework as metric classes.** For example, the IRIs of the FOOPS! tests:
  - identify a **test** (an implementation, `ftr:Test`), not a metric. The instances of a metric class are measurements, not runs of a program;
  - you would add axioms to a namespace you do not control (*ontology hijacking*). Whoever dereferences the IRI will not find your definition;
  - the framework publishes them as individuals, so they would also become classes (*punning*);
  - it would break consistency with the rest of OQUO.

  The alternative is to keep your own IRIs and link them with `rdfs:seeAlso` (or with `skos:closeMatch` to the metric and `dcterms:identifier` with the check id, if a more precise correspondence is wanted). The converter finds the metric with `?m rdfs:seeAlso <id> ; rdfs:subClassOf+ qm:QualityMeasure`. The `QualityMeasure` filter is needed because issue classes also have `seeAlso` to the same test. The only exception would be the framework's own authors publishing the module.
- **Once published, the IRIs of metrics, scales, issues and the agent do not change.** They are the contract with the tool that generates the results.

## Metric semantics

- **Polarity refers to the common scale.** If a metric measures a characteristic positively, its converted value is used as is. If it measures it negatively, it is inverted on the common scale at aggregation (in OQuaRE, `6 − v`). So polarity is not "fixed" by changing the conversion or the ranking function.
- **The ranking function describes the raw scale.** It says whether a higher value of the metric is better according to the framework itself. The conversion is what carries that criterion to the common scale.
- **Metric–characteristic associations:** when the framework defines them (for example, the classification of FOOPS! checks or O'FAIRe questions by FAIR principle), they are respected and cited. When it does not, the people responsible for the model decide them: ask them, or propose associations if they explicitly ask you to, and document that they were approved. Do not choose them on your own initiative.
- **Informative metrics:** if a metric has no good-or-bad criterion, it is modelled without a conversion and its definition says so. Bear in mind that it then takes no part in aggregation.
- **Non-numeric values:** some metrics can return a non-numeric value (NaN) in certain cases. For example, HURON's *systematic naming* does so when the ontology has no lexical regularities. Document that case in the definition. Those values are not converted.

## Conversions

- **Every threshold must have a documented origin.** In the published modules, the OQuaRE thresholds come from its documentation; the HURON ones, from the distribution of its metrics over the OBO Foundry ontologies, grouped into five ranges; FOOPS! multiplies the ratio by 100; O'FAIRe gives each number of credits the corresponding percentage of the question's maximum; and the KGHeartBeat ones were proposed by Claude at the request of the authors of the module, who approved them (defect proportions with thresholds 0.80/0.90/0.95/0.99, coverage proportions in quintiles).
- **Full coverage:** the whole range must be covered, with no gaps or overlaps. Check that no possible value always ends in the same category. For example, if a metric is a ratio between 0 and 1, thresholds designed for counts would always put it in the same category.
- **Conversions can be chained.** The tool also applies conversions whose input is the output scale of another conversion. Avoid creating cycles.

## Metadata

- **Do not put a version on the software agent.** The version changes with each evaluation, so it is represented by one agent per version, linked with `dcterms:isVersionOf`.
- **The framework's authors are not the module's authors.** The agent carries the authors of the framework. The module header carries whoever built the module.
- **Use IRIs instead of literals** in `schema:codeRepository`, `foaf:homepage`, `dc:source` and `dc:creator`.

## Publication

- **A published version is never modified.** Any change goes into a new version: bump the number, create a new tag, create a new version PURL and, if other modules must use it, update their imports.
- **After publishing a module, regenerate the results that include it**, because `/toOquoModel` and `/applyModel` embed the version that the PURL served at that moment.
