# OQUO plugin

A plugin that gives Claude the whole workflow of [OQUO](https://github.com/tecnomod-um/oquo), the Ontology QUality Ontology, which describes quality models and evaluation results with a shared vocabulary so that the results of different tools can be compared and combined.

```
1. Quality model          2. Framework module             3. OQUO-compliant results
   characteristics,   ──▶    metrics, raw scales,    ──▶     the tool's output as RDF, with the
   common scale              conversions, issues,            module applied and the values
                             software agent                  converted to the common scale
   └──────────── oquo-modules ────────────┘                 └──────── oquo-results ────────┘
```

| Skill | What Claude can do with it |
|---|---|
| `oquo-modules` | Build a quality model that extends `oquo-core` (like `oquo-fair-qm`), and a framework module that integrates the metrics of an evaluation tool (like `oquo-foops`), following the patterns, metadata conventions and design decisions of the published modules. Generate scale conversions from threshold tables and validate modules, optionally with HermiT. |
| `oquo-results` | Convert the output of an evaluation tool into OQUO-compliant RDF with [oquo-instance-creator](https://github.com/tecnomod-um/oquo-instance-creator) (Java library) or [its REST service](https://github.com/tecnomod-um/oquo-instance-creator-endpoint), check the results (counts, unconverted values, SHACL), compute characteristic scores, and set up a reproducible use case like those in [oquo-use-cases](https://github.com/tecnomod-um/oquo-use-cases). |

Each skill is used when its task comes up, and each one hands over to the other: `oquo-modules` points to `oquo-results` once a module is published, and `oquo-results` sends you back to `oquo-modules` when a framework has no module or the module needs fixing.

## Installation

**Claude Code:**

```
/plugin install oquo --marketplace tecnomod-um/oquo
```

On older versions of Claude Code, add the marketplace first and then install the plugin:

```
/plugin marketplace add tecnomod-um/oquo
/plugin install oquo@oquo
```

**Claude (web or desktop):** build the plugin file from this folder, and add it to Claude, if your plan and organisation allow it. The plugin file is a zip of the **contents** of `claude-plugin/`: the hidden folder `.claude-plugin/` (with `plugin.json`), `skills/` and this README must be at the top level of the zip, not inside a `claude-plugin/` folder.

```bash
git clone https://github.com/tecnomod-um/oquo
cd oquo/claude-plugin
zip -r ../oquo.plugin . -x '*.DS_Store'
```

To use only one of the skills, zip its folder instead (here the folder itself goes in the zip):

```bash
cd oquo/claude-plugin/skills
zip -r ../../oquo-results.zip oquo-results -x '*.DS_Store'
```

If you use another zip tool, check that it includes hidden folders: without `.claude-plugin/`, the zip is not a valid plugin.

## Contents

```
oquo/
├── .claude-plugin/plugin.json
└── skills/
    ├── oquo-modules/
    │   ├── SKILL.md
    │   ├── references/     quality-model, framework-module, metadata, design-decisions
    │   ├── assets/         Turtle templates of a quality model and a framework module
    │   └── scripts/        generate_conversions.py, validate_module.py, convert.py
    └── oquo-results/
        ├── SKILL.md
        ├── references/     integration-paths, observation-fields, validation-and-queries,
        │                   reproducible-use-case
        ├── assets/         evaluate-template.sh
        └── scripts/        converter_template.py, check_results.py
```

## Requirements of the scripts

- Python 3.9 or later, with `pip install rdflib requests`.
- `pip install pyshacl` to validate results with SHACL.
- `pip install owlready2` (which ships HermiT) and Java to check modules with a reasoner.
- To convert results: the public instance of the service (`https://semantics.inf.um.es/oquo-instance-creator/`) or a local one (`java -jar oquo-instance-creator-endpoint-<version>.jar`, Java 17 or later).

## Using the scripts without Claude

```bash
# Validate a framework module with what it imports, and reason with HermiT
python3 skills/oquo-modules/scripts/validate_module.py oquo-foops.owl --with oquo-core.owl oquo-fair-qm.owl --reason

# Generate scale conversions from a table of thresholds (input_scale, input, output)
python3 skills/oquo-modules/scripts/generate_conversions.py thresholds.tsv --output-scale fq:PercentageScale \
    --graphs oquo-core.owl oquo-fair-qm.owl my-module.ttl \
    --prefix p=https://purl.org/my-module# --prefix fq=https://purl.org/oquo-fair-qm# -o conversions.ttl

# Convert a tool's output (adapt the CONFIGURATION block of a copy of the template first)
python3 my_converter.py tool_output.json --module my-module.owl -o oquo_model.ttl

# Check the results, validate them and compute scores at ontology level
python3 skills/oquo-results/scripts/check_results.py oquo_model.ttl --shacl oquo-shapes.ttl \
    --scores --subject-type http://www.w3.org/2002/07/owl#Ontology
```

## Citing OQUO

Abad-Navarro, F., Duque-Ramos, A., Quesada-Martínez, M., Juanes-Cortés, B. and Fernández-Breis, J. T. (2026). OQUO: Towards a Unified Semantic Model of Ontology Quality. In *Proceedings of IC3K 2026 – KEOD*, pp. 1037–1044. https://doi.org/10.5220/0015451300004985
