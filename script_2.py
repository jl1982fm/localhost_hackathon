
# Write docker-compose and requirements files for quick deployment
requirements = """# Hospital Patient Tracking Pipeline – Dependencies
cognee>=0.1.40
openai>=1.30.0
pydantic>=2.7.0
asyncio
neo4j>=5.20.0          # optional: production graph DB
qdrant-client>=1.9.0   # optional: production vector store
python-dotenv>=1.0.0
fastapi>=0.111.0        # optional: REST API wrapper
uvicorn>=0.30.0
"""

docker_compose = """version: "3.9"
services:

  # ─── Application ────────────────────────────────
  pipeline:
    build: .
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - GRAPH_DATABASE_PROVIDER=neo4j
      - GRAPH_DATABASE_URL=bolt://neo4j:7687
      - GRAPH_DATABASE_USERNAME=neo4j
      - GRAPH_DATABASE_PASSWORD=password
      - VECTOR_DB_PROVIDER=qdrant
      - VECTOR_DB_URL=http://qdrant:6333
    depends_on:
      - neo4j
      - qdrant
    volumes:
      - .:/app

  # ─── Graph DB (Neo4j) ────────────────────────────
  neo4j:
    image: neo4j:5.20-community
    ports:
      - "7474:7474"   # browser
      - "7687:7687"   # bolt
    environment:
      - NEO4J_AUTH=neo4j/password
    volumes:
      - neo4j_data:/data

  # ─── Vector Store (Qdrant) ────────────────────────
  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
    volumes:
      - qdrant_data:/qdrant/storage

volumes:
  neo4j_data:
  qdrant_data:
"""

readme = """# Hospital Patient Sickness History Tracking Pipeline
## Powered by Cognee Knowledge Graph + Multi-Agent Architecture

### Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your OpenAI key
export OPENAI_API_KEY=sk-...

# 3. Run the demo
python hospital_cognee_pipeline.py

# 4. (Optional) Run with Neo4j + Qdrant via Docker
docker compose up
```

### Architecture

```
Raw Visit Data (JSON)
        │
        ▼
┌─────────────────┐    cognee.add()
│  IngestionAgent │ ── cognee.cognify(ontology) ──► Knowledge Graph
└─────────────────┘                                  (entities + edges)
        │
        ▼
┌─────────────────┐    GRAPH_COMPLETION search
│ DiagnosisAgent  │ ◄───────────────────────────── Knowledge Graph
└─────────────────┘    returns differential Dx
        │
        ▼
┌─────────────────┐    GRAPH_COMPLETION search
│ EvolutionAgent  │ ◄───────────────────────────── Knowledge Graph
└─────────────────┘    cognee.memify() → graph learns trajectory
        │
        ▼
┌─────────────────┐
│   AlertAgent    │    P1/P2 alerts if worsening/critical
└─────────────────┘
```

### Cognee Operations Used

| Operation | When | Purpose |
|-----------|------|---------|
| `cognee.add()` | Every visit | Ingest clinical narrative text |
| `cognee.cognify(ontology_file_path=...)` | Every visit | Build/update knowledge graph with medical ontology |
| `cognee.search(GRAPH_COMPLETION)` | Every agent query | Graph-aware semantic retrieval |
| `cognee.memify()` | After evolution assessment | Self-improve graph – prune stale nodes, strengthen edges |
| `cognee.improve()` | Periodic (cron/scheduler) | Bridge session memory → permanent memory |
| `add_data_points()` | Every visit | Insert structured Pydantic DataPoint nodes directly |

### Custom Data Models (DataPoint subclasses)
- `Patient` – demographics, allergies, chronic conditions
- `ClinicalVisit` – encounter metadata, ward, physician
- `Symptom` – name, severity, onset, duration
- `LabResult` – test name, value, reference range, abnormal flag
- `Diagnosis` – ICD-10 code, confidence, status
- `Treatment` – drug, dosage, route, outcome
- `EvolutionMarker` – trajectory, severity score, key drivers (agent-generated)

### Extending the Pipeline
- **Imaging Agent**: add DICOM metadata via `cognee.add(dicom_report_text)`
- **Medication Safety Agent**: query `"drug interactions for {patient_name}"` via `GRAPH_COMPLETION`
- **Discharge Planning Agent**: query evolution markers across last N visits
- **Population Health Agent**: `cross_patient_insight()` for cohort-level analytics
"""

with open("/home/user/requirements.txt", "w") as f:
    f.write(requirements)

with open("/home/user/docker-compose.yml", "w") as f:
    f.write(docker_compose)

with open("/home/user/README.md", "w") as f:
    f.write(readme)

print("All files written.")
