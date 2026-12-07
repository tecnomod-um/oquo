# Three ways of producing OQUO-compliant results

All three ways create the same RDF, because the REST service is a thin layer over the Java library:

| Repository | What it is |
|---|---|
| `tecnomod-um/oquo-instance-creator` | Java library (Apache Jena). Not in Maven Central: install it with `mvn install -DskipTests` (Java 8 by default, `-Pjava17` for Java 17) |
| `tecnomod-um/oquo-instance-creator-endpoint` | REST service (Spring Boot) over the library. Public instance: `https://semantics.inf.um.es/oquo-instance-creator/`. Jar in its Releases: `java -jar oquo-instance-creator-endpoint-<v>.jar --server.port=9000` (Java 17+) |
| `tecnomod-um/oquo-use-cases` | Worked examples: `services/` (Docker Compose with the endpoint, FOOPS! and `to-oquo-converter`) and one folder per framework with `evaluate.sh` |

Check the README of the version you use: the field names and methods below are those of library 0.0.10 and endpoint 0.0.7.

## What gets generated

For each observation, the library creates linked resources in the data namespace, with random UUIDs:

- `observation-<uuid>`, an `oboe:Observation`. It is also an `ipo:Symptom` if it detected issues;
- `metric-<uuid>`, an `oboe:Measurement` that is also an instance of your metric class;
- `qualityValue-<uuid>`, an `eval:QualityValue`, `oboe:MeasuredValue` and `prov:Entity`;
- `evaluation-<uuid>`, an `eval:Evaluation` and `prov:Activity`;
- `instant-<uuid>`, a `time:Instant`;
- optionally, `issue-<uuid>` and a per-version agent, `agent-<uuid>`.

When the module is applied (`/toOquoModel`, `/applyModel`, `createObservationsAndApplyModel`), the result also contains:

- **The module and all its imports**, without their `owl:imports` statements. This makes the file self-contained.
- **One converted value per original value and output scale**, created with the conversions of the module. Conversions are chained; there are nine types. A converted value:
  - is linked to the original with `prov:wasDerivedFrom`;
  - shares its measure, evaluation and agent;
  - on ordinal and nominal scales, has the category code (rank or label) as its literal and is linked to the category with `obo:IAO_0000136`.

  A value that matches no point mapping is not converted, and no error is reported.

## Path A: Java library (the tool is in Java)

This is what HURON and OQuaRE do: the tool writes the RDF itself.

```xml
<dependency>
    <groupId>es.um.dis.tecnomod</groupId>
    <artifactId>oquo-instance-creator</artifactId>
    <version>0.0.10</version>
</dependency>
```

```java
ObservationInfoDTO o = new ObservationInfoDTO();
o.setSourceDocumentIRI("https://example.org/my-ontology/v1.2.0");      // version IRI of the evaluated document
o.setSourceDocumentTypeIRI(OWL.Ontology.getURI());
o.setFeatureOfInterestIRI("https://example.org/my-ontology#SomeClass"); // the entity evaluated
o.setFeatureOfInterestTypeIRI(OWL.Class.getURI());
o.setMetricUsedIRI("https://purl.org/oquo-huron#NamesPerClassMetric");
o.setScaleIRI("https://purl.org/oquo-huron#NamesPerClassMetricScale");
o.setScaleTypeIRI("https://purl.org/oquo#RawScale");
o.setRankingFunctionIRI("http://purl.org/net/QualityModel#HigherBest");
o.setValue(Double.valueOf(0.85));
o.setTimestamp(runTimestamp);                                         // the same Calendar for the whole run
o.setAgentIRI("https://purl.org/oquo-huron#huron-software-agent");
o.setAgentTypeIRI("http://www.w3.org/ns/prov#SoftwareAgent");
o.setAgentVersion(toolVersion);

ObservationsInfoDTO all = new ObservationsInfoDTO();
all.setObservationsInfoDTO(observations);
Model model = InstanceCreator.createObservationsAndApplyModel(
        all, "https://purl.org/oquo-huron", "https://example.org/my-evaluations/");

ValidationReport report = RDFValidator.validate(model, "https://purl.org/oquo-huron");  // SHACL, shapes v2.2.2
model.setNsPrefixes(Namespaces.getPrefixMap());
model.write(out, "TURTLE");
```

- Use `InstanceCreator.createObservations(...)` to get the observations without the module. `InstanceCreator.applyModel(model, moduleIRI, ns)` applies the module afterwards.
- Ontologies are cached while the application runs. Call `JenaUtils.clearCache()` to read a new version of a module.
- `RDFValidator` reads the module in RDF/XML.

## Path B: `/applyModel` (the tool already writes OQUO RDF)

This path adds the module and the converted values to RDF that already has the observations. It is how `oquo-use-cases` processes the HURON output:

```bash
curl -fsS -X POST "https://semantics.inf.um.es/oquo-instance-creator/applyModel" \
     --url-query "ontologyIRI=https://purl.org/oquo-huron" \
     -H "Content-Type: text/turtle" \
     --data-binary @huron_results.ttl \
     -o oquo_model.ttl
```

- Use `--data-binary`, not `-d`, because `-d` removes the line breaks.
- The accepted syntaxes are `text/turtle`, `application/rdf+xml` and `application/n-triples`. Others are rejected with 415.

## Path C: a converter and `/toOquoModel` (any other tool)

The converter reads the tool's output, builds the observations (see `observation-fields.md`) and sends them in one request:

```python
import requests

resp = requests.post(
    "https://semantics.inf.um.es/oquo-instance-creator/toOquoModel",
    params={"ontologyIRI": "https://purl.org/oquo-foops",                # module of the framework
            "dataNamespace": "https://example.org/my-evaluations/"},     # optional, ends in / or #
    json={"observationsInfoDTO": observations},
    timeout=600)
resp.raise_for_status()
open("oquo_model.ttl", "w", encoding="utf-8").write(resp.text)
```

- `/toOquoObservation` takes the same body and returns only the observations.
- Query parameters must be URL-encoded. A `#` sent unencoded is treated as a fragment and never reaches the server. `requests` (`params=`) and `curl --url-query` (curl 7.87 or later) encode them for you.
- `scripts/converter_template.py` implements this path, with a check against the module first.

### As a service (the `to-oquo-converter` pattern)

In `oquo-use-cases/services/to-oquo-converter`, every framework is one file with a FastAPI `APIRouter`, and `main.py` only registers the routers:

```
to-oquo-converter/
├── main.py          app = FastAPI(...); app.include_router(foops.router); …
├── oquo_client.py   create_oquo_rdf(observations, ontology_iri=None) → /toOquoObservation or /toOquoModel
├── foops.py         POST /foopsToOquo, /foopsToOquoModel        (JSON body)
├── ofaire.py        POST /ofaireToOquo, /ofaireToOquoModel      (JSON body, optional ontologyIRI)
└── oquarekg.py      POST /oquarekgToOquo, /oquarekgToOquoModel  (CSV body, required graphIRI)
```

- The `...Model` routes take an optional `modelIRI` that defaults to the framework module. Do not call it `ontologyIRI` if that name is already used for the evaluated ontology.
- The URL of the instance creator comes from an environment variable (`OQUO_INSTANCE_CREATOR_URL`).
- Return HTTP 400 with a clear message for unexpected input: an unknown metric, no evaluated resource, several resources when only one IRI can be given, or a value that cannot be parsed.

## When the service fails

| Symptom | Cause |
|---|---|
| 500 from `/toOquoModel` or `/applyModel`; the log shows a Jena `HttpException` (403, 404) | The module or one of its imports could not be downloaded. Check that the PURL and the version PURLs it imports resolve, or pass the URL of the file |
| 400 | `dataNamespace` is not an absolute http(s) IRI ending in `/` or `#`, or the RDF cannot be parsed |
| The result has no converted values | `/toOquoObservation` was used, or the scale IRIs of the observations are not the input scales of the module's conversions |
| Some values are not converted | They fall outside the point mappings (fix the module) or are not numbers |
