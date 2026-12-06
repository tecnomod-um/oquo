---
name: oquo-results
description: "Converts the results of a quality evaluation tool into OQUO-compliant RDF with oquo-instance-creator, applies the framework module to get values on the quality model's scale, and validates and scores the results. Use when asked to convert, validate or aggregate evaluation results with OQUO."
---

# OQUO-compliant evaluation results

This skill covers the last step of the OQUO workflow. Once a framework has an OQUO module that describes its metrics (see the `oquo-modules` skill), its results can be turned into RDF that follows OQUO. That RDF includes the module and the values converted to the common scale of the quality model, so the results can be compared and combined with those of other frameworks.

## Skill files

- `references/integration-paths.md`: the three ways of producing the RDF, with code. **Read it first.**
- `references/observation-fields.md`: how to fill each field of an observation, including the value for each type of scale.
- `references/validation-and-queries.md`: SHACL validation, the checks to make, the aggregation query and a troubleshooting table.
- `references/reproducible-use-case.md`: the layout of a reproducible use case (raw output, RDF, versions, `evaluate.sh`).
- `scripts/converter_template.py`: a converter from a tool's output to OQUO, filled in for FOOPS! as an example. It reads each metric's scale and ranking function from the module, so a wrong IRI fails before the service is called.
- `scripts/check_results.py`: counts and checks the results, explains why values were not converted, validates with SHACL and computes characteristic scores.
- `assets/evaluate-template.sh`: a script that runs the tool, converts the results and records the versions.

The scripts need `pip install rdflib requests`, and `pip install pyshacl` for `--shacl`.

## Before you start

1. **The framework module must exist and be reachable.** Check that it is published and that its PURL, and those of its imports, resolve. If there is no module, build it first with the `oquo-modules` skill. If the module is not published yet, the service can receive the URL of the file on GitHub, but only if its `owl:imports` also resolve.
2. **Know what the tool produces.** Get a real output file of the tool, not just its documentation, and check:
   - its format;
   - how it identifies each metric;
   - which entity each value refers to (the whole resource or each term);
   - how it reports problems;
   - what it writes when a value cannot be computed.
3. **Choose the integration path** (`references/integration-paths.md`):

| The tool… | Path | Example |
|---|---|---|
| is written in Java and can be changed | The `oquo-instance-creator` library, with `createObservationsAndApplyModel` | HURON, OQuaRE |
| already writes OQUO RDF (observations only) | `POST /applyModel` with that RDF and the module IRI | HURON results + `oquo-huron` |
| writes JSON, CSV, XML… and is not yours, or is not in Java | A converter that builds the observations and calls `POST /toOquoModel` | FOOPS!, O'FAIRe, OQuaRE-KG in `oquo-use-cases/services/to-oquo-converter` |

4. **Data namespace.** The instances are created in `https://purl.org/oquo-data/` by default. That namespace is fine for tests, but anything that will be published needs a namespace of the user's own (`dataNamespace`). Ask which one.

## Workflow for a new converter

1. **Map identifiers explicitly.** Write a dictionary from each metric (and issue) identifier of the tool to the IRI of the module. Never derive a metric IRI from the tool's identifier, and never use the tool's IRIs as metrics. Fail on any identifier that is not in the dictionary, so that new metrics in a new version of the tool are not lost silently.
2. **Read the rest from the module.** Take each metric's raw scale (`qm:hasScale value`) and ranking function from the module. `scripts/converter_template.py` does this. If you copy the pattern of `foops.py` instead (scale = metric IRI + `Scale`, a fixed ranking function), check every pair against the module.
3. **Build one observation per value** following `references/observation-fields.md`. In particular:
   - one timestamp per run;
   - the exact version of the tool in `agentVersion`;
   - the version IRI of the evaluated document;
   - `hostAsset` on every issue.
4. **Skip values that cannot be computed** (empty, NaN, "N/A") and report them, rather than sending a value the conversions cannot handle.
5. **Call `/toOquoModel`** (or use the library). The public instance is `https://semantics.inf.um.es/oquo-instance-creator/`; for large volumes or offline work, run the endpoint jar locally.
6. **Check the result** with `scripts/check_results.py` (see below) before publishing it.
7. **Make it reproducible** (`references/reproducible-use-case.md`): keep the raw output of the tool, the RDF, the versions used and the script that produced them.

If the converter will be a service, add it as one more route of a FastAPI app, following `to-oquo-converter` (one file per framework with an `APIRouter`, and a shared client for the instance creator). Offer two routes: `/<tool>ToOquo`, which returns only the observations, and `/<tool>ToOquoModel`, which also applies the module and takes an optional `modelIRI` that defaults to the framework module.

## Checking the results

```bash
python3 scripts/check_results.py oquo_model.ttl --shacl oquo-shapes.ttl --scores
```

- **Counts per framework:** evaluations, evaluated subjects, raw values, converted values and issues. Compare them with the tool's output: one raw value per metric and entity, and one issue per problem reported.
- **Unconverted values:** every raw value of a non-informative metric must have a converted value. The script separates the possible causes:
  - metrics without a conversion in the module;
  - values outside every point mapping, which means a gap in the thresholds and is fixed in the module, not in the converter;
  - values that are not numbers.
- **SHACL:** use the shapes of the OQUO version that the module imports (`https://raw.githubusercontent.com/tecnomod-um/oquo/vX.Y.Z/SHACL/oquo-shapes.ttl`). The files produced by `/toOquoModel` and `/applyModel` are self-contained, so they can be validated without loading anything else.
- **Scores:** the mean of the converted values per characteristic and framework, with values from negative associations inverted on the common scale. If the tool evaluates each term as well as the whole resource, use `--subject-type` to score one level only. Otherwise the scores mix both levels.

## How to work

- **Test with a real output of the tool** and show the counts to the user before saying the conversion works.
- **Problems in the module are fixed in the module.** If values are left unconverted, a metric IRI does not exist, or a ranking function does not match, explain the cause and point to the `oquo-modules` skill. Do not patch it in the converter, for example by clamping values or changing the ranking function.
- **The service creates new random IRIs on every call.** Regenerating results replaces the file; it never updates it. Regenerate after any new version of the module, because the result embeds the module version that the PURL served at that moment.
- **Do not call the public instance with data the user has not agreed to send.** If the results are confidential, run the endpoint locally.
