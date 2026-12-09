---
name: oquo-modules
description: "Builds OQUO (Ontology QUality Ontology) modules in OWL: quality models that extend oquo-core, and framework modules with metrics, raw scales, scale conversions, issue types and a software agent. Use when asked to create or review an OQUO quality model or to integrate an evaluation tool's metrics into OQUO."
---

# OQUO modules: quality models and frameworks

OQUO (https://github.com/tecnomod-um/oquo) describes quality models and evaluation results with a shared vocabulary, so that the results of tools developed separately can be compared and combined. It has three levels, and each level imports a **specific version** of the level above:

| Level | Contents | Published examples |
|---|---|---|
| 1. Core (`oquo-core`) | Generic vocabulary: characteristics, measures, scales, conversions, evaluations, issues and provenance | `https://purl.org/oquo-core/v2.2.2` |
| 2. Quality model | Characteristics, subcharacteristics and the **common scale** on which they are assessed. No metrics | `oquo-oquare-qm` (ontologies; ordinal, 5 categories), `oquo-fair-qm` (FAIR principles; percentage 0–100) and `oquo-oquarekg-qm` (knowledge graphs; ordinal, 5 categories) |
| 3. Framework | The metrics of a tool, their raw scales, the characteristics they measure, conversions to the common scale, issue types and the software agent | `oquo-huron`, `oquo-oquare` (OQuaRE model); `oquo-foops`, `oquo-ofaire` (FAIR model); `oquo-oquarekg`, `oquo-kgheartbeat` (OQuaRE-KG model) |

This skill builds levels 2 and 3. **The core is never modified.**

## Skill files

- `references/quality-model.md`: level 2 patterns, with real examples.
- `references/framework-module.md`: level 3 patterns, including the nine conversion classes and the properties of each mapping.
- `references/metadata.md`: the ontology header and the annotations that every module must have.
- `references/design-decisions.md`: design criteria that are already settled, and frequent mistakes. **Read it before proposing anything outside the patterns.**
- `assets/quality-model-template.ttl` and `assets/framework-module-template.ttl`: Turtle templates to fill in.
- `scripts/generate_conversions.py`: generates scale conversions from a TSV table of thresholds.
- `scripts/validate_module.py`: checks the structure of a module and, with `--reason`, its consistency with HermiT.
- `scripts/convert.py`: merges files and converts between Turtle and RDF/XML without breaking `"INF"^^xsd:double` values. rdflib rewrites them as `inf`, which HermiT rejects.

The scripts need `pip install rdflib`. `--reason` also needs `pip install owlready2`, which ships HermiT, and Java.

## Before you start: decisions to settle

Ask the user for anything that is missing. Each of these decisions changes what gets built:

1. **New quality model or an existing one?** If the framework measures the characteristics of a model that already exists, only the framework module is needed, and it imports that model. Its results can then be combined with those of other frameworks of the same model. If the framework defines its own characteristics, both modules are needed.
2. **What is the common scale of the model?** It can be ordinal with categories (like OQuaRE) or cardinal with bounds (like the FAIR percentage), and it always has a ranking function (`HigherBest` or `LowerBest`). A scale from another model **cannot be reused** without importing that whole model.
3. **What is the source?** The publication (DOI) of the model or framework, the authors' ORCIDs, the repository and the licence.
4. **Where do the conversion thresholds come from?** Every threshold must have a documented origin: the framework documentation, a publication, a documented empirical analysis, or a proposal that the user explicitly asked for and approved, justified in `obo:IAO_0000116`. Do not choose thresholds on your own initiative. If there are none, ask, or leave the metric without a conversion (an informative metric) and say so.
5. **Which names will be used?** The module name must be the same in the PURL (`https://purl.org/<name>`), the namespace (`https://purl.org/<name>#`), the preferred prefix and the file (`<name>.owl`). By convention, quality models end in `-qm`.

## Workflow

### A. Quality model (level 2)

Read `references/quality-model.md` and start from `assets/quality-model-template.ttl`.

1. **Header.** Fill it in following `references/metadata.md`. Import the core **by its version IRI** and declare `owl:versionIRI`.
2. **Characteristics and subcharacteristics.** Each one is a subclass of `qm:QualityCharacteristic`. A characteristic with subcharacteristics has one `qm:hasSubCharacteristic some <Sub>` restriction per subcharacteristic, and an `only` closure with the union of all of them. All the characteristics go in one `owl:AllDisjointClasses`.
3. **Texts.** Each characteristic has `rdfs:label`, a full definition (`obo:IAO_0000115`), a short `rdfs:comment`, its acronym if it has one, and the source of the definition (`obo:IAO_0000119`). Definitions start with "Degree to which…" and explain what the characteristic means when the evaluated resource is an ontology, or the kind of resource the model is for, such as a knowledge graph.
4. **Common scale.** It is an individual of an OM scale class with `qm:hasRankigFunction`, `rdfs:label` and a definition. A cardinal scale also has its bounds. An ordinal scale has categories, which are individuals of a class of the module that is a subclass of `qm:OrdinalScaleItem`, each with `om:rank`; the scale links them with `om:element`. Add a usage example (`obo:IAO_0000112`) that explains how to read a value.

### B. Framework module (level 3)

Read `references/framework-module.md` and start from `assets/framework-module-template.ttl`.

1. **Inventory.** From the framework documentation (or one of its real outputs), list the metrics or checks. For each one, note what it returns, its range, whether a higher value is better and which characteristics of the model it measures. If the tool classifies its checks by principle or characteristic, use that classification and cite it. If any association is doubtful, show the inventory to the user before writing the module.
2. **Metrics.** Each metric is a subclass of `qm:DerivedMeasure` (or of another subclass of `qm:QualityMeasure`) with these restrictions:
   - `qm:hasScale value <raw scale of the metric>`;
   - `oquo:measuresCharacteristicPositively some <C>` or `oquo:measuresCharacteristicNegatively some <C>`, one per characteristic;
   - one `only` closure for each association property the metric uses.

   It also has a label, a definition (what it measures, how the raw value is computed, its range and whether higher is better), a comment, an acronym, `dc:source` and, if it exists, `rdfs:seeAlso` to its page in the original framework.
3. **Raw scales.** There is one individual per metric, typed as `oquo:RawScale` and as an OM scale (`om:Ratio_scale` for counts, ratios and percentages; `om:Ordinal_scale` for levels; `om:Nominal_scale` for unordered categories). It has `qm:hasRankigFunction`, a label, a definition and, if known, its bounds.
4. **Conversions.** There is one per metric that will be aggregated, from its raw scale to the common scale of the model. Its type depends on the two scales (cardinal, ordinal or nominal). Generate them with `scripts/generate_conversions.py` from a TSV of thresholds instead of writing them by hand. If the common scale is the OQuaRE one, there is also the official tool `oquo-scale-conversion-creator`.
5. **Issues.** There is a root class for the framework (`<Framework>Issue`), a subclass of `oquo:IssueByNonConformity` (or of a severity, such as `oquo:MajorIssue`). Below it go the concrete issue types, each with a definition and, where relevant, `oquo:hasRecommendation`. They are only needed if the tool reports specific problems.
6. **Software agent.** It is an individual of `prov:SoftwareAgent` (`<name>-software-agent`) with a definition, `dc:creator` (the authors of the framework, not of the module), `dc:source`, `foaf:homepage` and `schema:codeRepository`. **Do not give it a version**: the version goes in the results, in a separate agent linked with `dcterms:isVersionOf`.

### C. Check

1. Run `python3 scripts/validate_module.py <module> --with <imported files…>` and fix every error. Review the warnings too.
2. If Java is available, add `--reason` to check consistency with HermiT. Also recommend that the user opens the module in Protégé with HermiT and Pellet.
3. To pass the imported files to `--with`, download them from GitHub. The core and the quality models are in `tecnomod-um/oquo`, in `ontology/oquo-core.owl` and `ontology/quality_models/`. Use the tag of the version that the module imports.
4. The final test of a framework module is converting a real output of the tool with it (the `oquo-results` skill). That shows whether metric IRIs, scales and conversions work in practice: for example, whether some values fall outside the thresholds.

### D. Publish

Explain these steps to the user; do not do them on their behalf:

1. Save the `.owl` file (RDF/XML, as Protégé saves it) in the repository of the framework or model.
2. Create a tag and a release (`<name>/v1.0.0`).
3. Create two PURLs, the general one (`https://purl.org/<name>`) and the version one (`…/v1.0.0`), pointing to the file at that tag.
4. Check that they resolve: `curl -sL -H "Accept: application/rdf+xml" https://purl.org/<name>/v1.0.0 | grep versionIRI`.

Any change to a published module goes into a new version. A published version is never modified.

### E. Next step: results

Once the framework module is published, the framework's results can be converted into OQUO-compliant RDF, with the module applied and the values converted to the common scale. That is the job of the `oquo-results` skill: suggest it to the user, and use it if it is available.

## How to work

- **Copy the patterns of the published modules; do not invent new structures.** If a detail is missing, clone `tecnomod-um/oquo` (core and quality models), `tecnomod-um/huron` (`ontology/oquo-huron.owl`), `tecnomod-um/oquare` (`oquare_ontology/oquo-oquare.owl`), `tecnomod-um/oquare-kg` (`ontology/oquo-oquarekg-qm.owl` and `ontology/oquo-oquarekg.owl`) and `tecnomod-um/oquo-use-cases` (`FAIR/*/oquo_module/` and `OQuaRE-KG/KGHEARTBEAT/oquo_module/`) and look at how it is done. PURLs are not always reachable from a shell, but GitHub usually is.
- **Keep the ontology's names exactly as they are.** The property is called `qm:hasRankigFunction`, with the typo inherited from QMO. Do not "fix" it.
- **Deliver the whole module in one file**, without fragments to paste by hand, unless the user asks for a single change. If the user works in Protégé, deliver RDF/XML produced with `scripts/convert.py`, merging the module and its conversions. Otherwise, deliver Turtle.
- **Check before saying something is right.** If the user asks you to review a module or compare versions, compare the graphs with rdflib (isomorphism, triples only in one of them, entities declared in two files) and give the figures.
- **Be direct about problems.** If a request breaks a convention (for example, using the IRIs of someone else's framework as classes), explain why with the arguments in `references/design-decisions.md` and propose the alternative.
