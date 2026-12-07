# A reproducible use case

`tecnomod-um/oquo-use-cases` publishes the results of each framework so that anyone can regenerate them and check them against the tool's output. Follow the same layout for a new framework:

```
<QualityModel>/<FRAMEWORK>/
├── evaluate.sh                    runs the tool, converts the results, records the versions
├── README.md                      what is evaluated, how, and what each output contains
├── source_results/
│   ├── <tool>_results.<ext>       the tool's output, exactly as it was produced
│   └── environment.txt            date, evaluated resource and checksum, tool version, images
├── oquo_module/                   (only if the module is not published elsewhere)
└── oquo_compliant_results/
    └── oquo_model.ttl             the self-contained OQUO result (/toOquoModel or /applyModel)
```

The folder goes under the quality model the framework implements (`FAIR/`, `OQuaRE/`, or a new top-level folder for a new model).

## Rules

- **Keep the tool's raw output.** The RDF can then be regenerated, and checked, without running the tool again, which can take hours or depend on a service that changes.
- **Fix every version:**
  - the tool (a release, a jar in the folder, or a commit hash);
  - the Docker images (record their digests);
  - the endpoint and library (their release);
  - the modules (their PURLs resolve to a tagged release).
- **Identify the evaluated resource by its version IRI** (for example, `https://purl.org/oquo-core/v2.2.2`), and record the SHA-256 of the content that was evaluated. A version IRI can be served with different content over time.
- **One script per framework, `evaluate.sh`**, with the evaluated resource as an optional argument. It should:
  - fail early if a service it needs is not running;
  - write the raw output, the RDF and `environment.txt`.
- **Validate before committing:** run `shacl_validation.sh` (or `pyshacl`) and `check_results.py`, and compare the counts with the tool's output.
- **Regenerate after a module changes.** The RDF embeds the module version that its PURL served when the RDF was generated.
- **To cite the results**, publish them in a repository with a DOI (such as Zenodo) and use that IRI. The published graph can itself be evaluated, for example as a knowledge graph.

## `environment.txt`

```
date: 2026-12-06T17:56:48Z
ontology: https://purl.org/oquo-core/v2.2.2
ontology sha256: 3f1c…
tool: FOOPS! 0.4.0
images:
  services-foops -> built locally
  services-oquo-instance-creator -> built locally
OQUO module: https://purl.org/oquo-foops
```

`assets/evaluate-template.sh` is a starting point, built from the FOOPS! and HURON scripts of `oquo-use-cases`.
