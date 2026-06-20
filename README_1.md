# Hospital Patient Sickness History Tracking Pipeline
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
