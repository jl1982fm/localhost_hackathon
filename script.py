
# Create the full hospital patient sickness tracking pipeline using cognee
pipeline_code = '''#!/usr/bin/env python3
"""
Hospital Patient Sickness History Tracking Pipeline
Uses Cognee as the AI memory/knowledge graph backbone for learning agents.
Architecture:
  - Ingestion Agent     : records symptoms, vitals, lab results per visit
  - Evolution Agent     : tracks disease progression over time
  - Diagnosis Agent     : suggests differential diagnoses using graph context
  - Alert Agent         : fires alerts when a patient's trajectory worsens
  - Learning Loop       : cognee.memify() continuously enriches the graph
"""

import asyncio
import json
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from cognee.infrastructure.databases.graph.get_graph_engine import get_graph_engine

# ─────────────────────────────────────────────
# 0.  DEPENDENCIES
# ─────────────────────────────────────────────
# pip install cognee openai asyncio pydantic

import cognee
from cognee.modules.graph.utils import get_graph_from_model
from cognee.api.v1.add.add_data import add_data          # low-level add
from cognee.modules.search.types import SearchType
from cognee.shared.data_models import DataPoint, Edge

# ─────────────────────────────────────────────
# 1.  CUSTOM DATA MODELS  (Pydantic / DataPoint)
# ─────────────────────────────────────────────

class Patient(DataPoint):
    """Node: a hospital patient."""
    patient_id: str
    name: str
    dob: str                          # YYYY-MM-DD
    gender: str
    blood_type: Optional[str] = None
    allergies: list[str] = Field(default_factory=list)
    chronic_conditions: list[str] = Field(default_factory=list)

    _metadata: dict = {"index_fields": ["patient_id", "name"]}


class ClinicalVisit(DataPoint):
    """Node: a single hospital/clinic encounter."""
    visit_id: str
    visit_date: str                   # ISO-8601
    visit_type: str                   # admission / outpatient / emergency
    ward: Optional[str] = None
    attending_physician: Optional[str] = None
    chief_complaint: str
    # Linked back to patient via relationship
    patient_id: str

    _metadata: dict = {"index_fields": ["visit_id", "chief_complaint"]}


class Symptom(DataPoint):
    """Node: a clinical symptom recorded at a visit."""
    symptom_id: str
    name: str
    severity: str                     # mild / moderate / severe / critical
    onset_date: str
    duration_days: Optional[int] = None
    notes: Optional[str] = None
    visit_id: str

    _metadata: dict = {"index_fields": ["name", "severity"]}


class LabResult(DataPoint):
    """Node: a laboratory or imaging result."""
    result_id: str
    test_name: str
    value: float
    unit: str
    reference_range: str
    is_abnormal: bool
    collection_date: str
    visit_id: str

    _metadata: dict = {"index_fields": ["test_name", "is_abnormal"]}


class Diagnosis(DataPoint):
    """Node: a clinical diagnosis."""
    diagnosis_id: str
    icd10_code: str
    description: str
    confidence: float                 # 0.0 – 1.0
    diagnosed_date: str
    status: str                       # active / resolved / chronic
    visit_id: str

    _metadata: dict = {"index_fields": ["icd10_code", "description", "status"]}


class Treatment(DataPoint):
    """Node: a prescribed treatment or medication."""
    treatment_id: str
    name: str
    dosage: Optional[str] = None
    route: Optional[str] = None
    start_date: str
    end_date: Optional[str] = None
    outcome: Optional[str] = None
    visit_id: str

    _metadata: dict = {"index_fields": ["name", "outcome"]}


class EvolutionMarker(DataPoint):
    """Node: snapshot of patient condition trajectory (created by Evolution Agent)."""
    marker_id: str
    patient_id: str
    assessment_date: str
    trajectory: str                   # improving / stable / worsening / critical
    severity_score: float             # 0–10 composite score
    key_drivers: list[str] = Field(default_factory=list)
    agent_notes: Optional[str] = None

    _metadata: dict = {"index_fields": ["trajectory", "severity_score"]}


# ─────────────────────────────────────────────
# 2.  HELPER – insert structured nodes + edges
# ─────────────────────────────────────────────

async def insert_data_points(nodes: list[DataPoint]):
    """Insert custom DataPoint nodes directly into the cognee graph."""
    from cognee.modules.graph.utils import add_data_points as _add
    await _add(nodes)


# ─────────────────────────────────────────────
# 3.  INGESTION AGENT
# ─────────────────────────────────────────────

class IngestionAgent:
    """
    Receives raw patient visit data (JSON / dict) and:
      1. Creates structured DataPoint nodes.
      2. Calls cognee.add() with a free-text clinical narrative.
      3. Calls cognee.cognify() to build / update the knowledge graph.
    """

    DATASET = "patient_history"

    async def ingest_visit(self, visit_data: dict) -> str:
        """
        visit_data keys:
            patient, visit, symptoms[], lab_results[], diagnoses[], treatments[]
        Returns: visit_id
        """
        p = visit_data["patient"]
        v = visit_data["visit"]

        # ── 3a. Build DataPoint nodes ──────────────────────────────────────
        patient_node = Patient(
            patient_id=p["patient_id"],
            name=p["name"],
            dob=p["dob"],
            gender=p["gender"],
            blood_type=p.get("blood_type"),
            allergies=p.get("allergies", []),
            chronic_conditions=p.get("chronic_conditions", []),
        )

        visit_node = ClinicalVisit(
            visit_id=v["visit_id"],
            visit_date=v["visit_date"],
            visit_type=v["visit_type"],
            ward=v.get("ward"),
            attending_physician=v.get("attending_physician"),
            chief_complaint=v["chief_complaint"],
            patient_id=p["patient_id"],
        )

        symptom_nodes = [
            Symptom(
                symptom_id=f"{v['visit_id']}_sym_{i}",
                name=s["name"],
                severity=s["severity"],
                onset_date=s.get("onset_date", v["visit_date"]),
                duration_days=s.get("duration_days"),
                notes=s.get("notes"),
                visit_id=v["visit_id"],
            )
            for i, s in enumerate(visit_data.get("symptoms", []))
        ]

        lab_nodes = [
            LabResult(
                result_id=f"{v['visit_id']}_lab_{i}",
                test_name=lr["test_name"],
                value=float(lr["value"]),
                unit=lr["unit"],
                reference_range=lr["reference_range"],
                is_abnormal=lr.get("is_abnormal", False),
                collection_date=lr.get("collection_date", v["visit_date"]),
                visit_id=v["visit_id"],
            )
            for i, lr in enumerate(visit_data.get("lab_results", []))
        ]

        dx_nodes = [
            Diagnosis(
                diagnosis_id=f"{v['visit_id']}_dx_{i}",
                icd10_code=dx["icd10_code"],
                description=dx["description"],
                confidence=float(dx.get("confidence", 0.8)),
                diagnosed_date=dx.get("diagnosed_date", v["visit_date"]),
                status=dx.get("status", "active"),
                visit_id=v["visit_id"],
            )
            for i, dx in enumerate(visit_data.get("diagnoses", []))
        ]

        tx_nodes = [
            Treatment(
                treatment_id=f"{v['visit_id']}_tx_{i}",
                name=tx["name"],
                dosage=tx.get("dosage"),
                route=tx.get("route"),
                start_date=tx.get("start_date", v["visit_date"]),
                end_date=tx.get("end_date"),
                outcome=tx.get("outcome"),
                visit_id=v["visit_id"],
            )
            for i, tx in enumerate(visit_data.get("treatments", []))
        ]

        # ── 3b. Insert nodes into cognee graph ─────────────────────────────
        all_nodes = [patient_node, visit_node] + symptom_nodes + lab_nodes + dx_nodes + tx_nodes
        await insert_data_points(all_nodes)

        # ── 3c. Build clinical narrative and cognify ────────────────────────
        narrative = self._build_narrative(visit_data)
        await cognee.add(narrative, dataset_name=self.DATASET)

        await cognee.cognify(
            datasets=[self.DATASET],
            custom_prompt=(
                "You are a clinical knowledge extraction AI. "
                "Extract medical entities: symptoms, diagnoses (with ICD-10), "
                "lab results, treatments, patient demographics. "
                "Link symptoms to diagnoses and diagnoses to treatments. "
                "Mark temporal relationships (onset → diagnosis → treatment). "
                "Flag any abnormal lab values and connect them to relevant diagnoses."
            ),
        )

        print(f"[IngestionAgent] Visit {v['visit_id']} for patient {p['name']} ingested.")
        return v["visit_id"]

    @staticmethod
    def _build_narrative(d: dict) -> str:
        p, v = d["patient"], d["visit"]
        syms = ", ".join(s["name"] + f" ({s['severity']})" for s in d.get("symptoms", []))
        labs = "; ".join(
            f"{l['test_name']}={l['value']}{l['unit']} [ref {l['reference_range']}]{'*ABNORMAL*' if l.get('is_abnormal') else ''}"
            for l in d.get("lab_results", [])
        )
        dxs = ", ".join(f"{dx['description']} ({dx['icd10_code']})" for dx in d.get("diagnoses", []))
        txs = ", ".join(
            f"{tx['name']}{(' ' + tx['dosage']) if tx.get('dosage') else ''}"
            for tx in d.get("treatments", [])
        )
        return (
            f"Patient: {p['name']} (DOB: {p['dob']}, {p['gender']}, Blood: {p.get('blood_type','?')}). "
            f"Chronic conditions: {', '.join(p.get('chronic_conditions', ['none']))}. "
            f"Allergies: {', '.join(p.get('allergies', ['none']))}. "
            f"Visit date: {v['visit_date']} ({v['visit_type']}). "
            f"Chief complaint: {v['chief_complaint']}. "
            f"Symptoms: {syms or 'none reported'}. "
            f"Lab results: {labs or 'none'}. "
            f"Diagnoses: {dxs or 'pending'}. "
            f"Treatments: {txs or 'none prescribed'}."
        )


# ─────────────────────────────────────────────
# 4.  EVOLUTION AGENT  (tracks trajectory)
# ─────────────────────────────────────────────

class EvolutionAgent:
    """
    Queries cognee to assess how a patient's condition has evolved.
    Computes a severity score from recent visits and logs an EvolutionMarker.
    Calls cognee.memify() so the graph learns from trajectory patterns.
    """

    DATASET = IngestionAgent.DATASET

    async def assess_patient(self, patient_id: str, patient_name: str) -> dict:
        # ── 4a. Query the graph for full patient history ───────────────────
        history_results = await cognee.search(
            query_text=f"Complete medical history and all symptoms for patient {patient_name}",
            query_type=SearchType.GRAPH_COMPLETION,
        )

        recent_labs = await cognee.search(
            query_text=f"Abnormal lab results and worsening indicators for {patient_name}",
            query_type=SearchType.GRAPH_COMPLETION,
        )

        trajectory_results = await cognee.search(
            query_text=f"Disease progression and treatment outcomes for {patient_name}",
            query_type=SearchType.GRAPH_COMPLETION,
        )

        # ── 4b. Derive a simple severity score heuristic ───────────────────
        context_text = " ".join([
            str(r) for r in (history_results + recent_labs + trajectory_results)
        ]).lower()

        severity_score = 3.0  # baseline
        trajectory = "stable"

        worsening_keywords = ["critical", "severe", "abnormal", "emergency", "deteriorat", "worsening"]
        improving_keywords = ["improving", "resolved", "better", "recovery", "remission"]
        critical_keywords = ["icu", "intubat", "sepsis", "shock", "cardiac arrest"]

        worsening_count = sum(context_text.count(k) for k in worsening_keywords)
        improving_count = sum(context_text.count(k) for k in improving_keywords)
        critical_count  = sum(context_text.count(k) for k in critical_keywords)

        if critical_count > 0:
            severity_score = min(10.0, 7.0 + critical_count * 0.5)
            trajectory = "critical"
        elif worsening_count > improving_count + 1:
            severity_score = min(10.0, 5.0 + worsening_count * 0.3)
            trajectory = "worsening"
        elif improving_count > worsening_count:
            severity_score = max(1.0, 3.0 - improving_count * 0.4)
            trajectory = "improving"

        key_drivers = [k for k in worsening_keywords if k in context_text][:4]

        # ── 4c. Persist EvolutionMarker ────────────────────────────────────
        marker = EvolutionMarker(
            marker_id=f"{patient_id}_evo_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            patient_id=patient_id,
            assessment_date=datetime.utcnow().isoformat(),
            trajectory=trajectory,
            severity_score=round(severity_score, 2),
            key_drivers=key_drivers,
            agent_notes=f"Auto-assessed by EvolutionAgent on {datetime.utcnow().date()}",
        )
        await insert_data_points([marker])

        # ── 4d. Run memify to let cognee learn from this trajectory ────────
        await cognee.memify(dataset=self.DATASET)

        result = {
            "patient_id": patient_id,
            "trajectory": trajectory,
            "severity_score": round(severity_score, 2),
            "key_drivers": key_drivers,
            "assessed_at": marker.assessment_date,
        }
        print(f"[EvolutionAgent] {patient_name}: {trajectory} (score={severity_score:.1f})")
        return result


# ─────────────────────────────────────────────
# 5.  DIAGNOSIS AGENT
# ─────────────────────────────────────────────

class DiagnosisAgent:
    """
    Queries cognee's knowledge graph to generate a differential diagnosis
    based on current symptoms and patient history.
    """

    async def suggest_differentials(
        self,
        patient_name: str,
        current_symptoms: list[str],
    ) -> list[str]:
        symptom_list = ", ".join(current_symptoms)

        # Query with full graph context
        results = await cognee.search(
            query_text=(
                f"Given patient {patient_name} presenting with: {symptom_list} "
                f"and their prior medical history, what are the most likely diagnoses? "
                f"Include ICD-10 codes and supporting evidence from previous visits."
            ),
            query_type=SearchType.GRAPH_COMPLETION,
        )

        # Also check for similar patterns across all patients
        pattern_results = await cognee.search(
            query_text=f"Patients with similar symptoms to: {symptom_list}",
            query_type=SearchType.GRAPH_COMPLETION,
        )

        differentials = []
        for r in results[:5]:
            if isinstance(r, dict) and "text" in r:
                differentials.append(r["text"])
            elif isinstance(r, str):
                differentials.append(r)

        print(f"[DiagnosisAgent] {len(differentials)} differentials for {patient_name}.")
        return differentials


# ─────────────────────────────────────────────
# 6.  ALERT AGENT
# ─────────────────────────────────────────────

class AlertAgent:
    """
    Monitors EvolutionMarker nodes.
    Fires alerts when trajectory = 'worsening' or 'critical'.
    In production: hook to PagerDuty / Slack / EHR notification system.
    """

    ALERT_THRESHOLDS = {
        "critical":  {"score": 7.0, "priority": "P1 – IMMEDIATE"},
        "worsening": {"score": 5.0, "priority": "P2 – URGENT"},
    }

    async def check_and_alert(self, evolution: dict) -> Optional[dict]:
        traj = evolution["trajectory"]
        score = evolution["severity_score"]

        if traj not in self.ALERT_THRESHOLDS:
            return None

        threshold = self.ALERT_THRESHOLDS[traj]
        if score >= threshold["score"]:
            alert = {
                "alert_type": traj.upper(),
                "priority": threshold["priority"],
                "patient_id": evolution["patient_id"],
                "severity_score": score,
                "key_drivers": evolution["key_drivers"],
                "timestamp": datetime.utcnow().isoformat(),
                "action": "Notify attending physician and care team immediately.",
            }
            print(f"\n{'='*60}")
            print(f"  🚨 ALERT [{alert['priority']}]  Patient {alert['patient_id']}")
            print(f"     Severity: {score}  |  Trajectory: {traj}")
            print(f"     Drivers: {', '.join(alert['key_drivers']) or 'see notes'}")
            print(f"     Action : {alert['action']}")
            print(f"{'='*60}\n")
            return alert
        return None


# ─────────────────────────────────────────────
# 7.  ORCHESTRATOR PIPELINE
# ─────────────────────────────────────────────

class HospitalPipeline:
    """
    Orchestrates all agents in sequence for a patient visit intake.
    Flow:
        new visit data
            → IngestionAgent  (add + cognify)
            → DiagnosisAgent  (graph_completion query)
            → EvolutionAgent  (trajectory + memify)
            → AlertAgent      (conditional alerting)
    """

    def __init__(self):
        self.ingestion  = IngestionAgent()
        self.evolution  = EvolutionAgent()
        self.diagnosis  = DiagnosisAgent()
        self.alerts     = AlertAgent()

    async def setup(self):
        """Configure cognee storage. Call once at startup."""
        await cognee.config.set_llm_config({
            "provider": "openai",
            "model": "gpt-4o-mini",
        })
        # Optional: swap to Neo4j/Memgraph for production
        # await cognee.config.set_graph_database_config({"provider": "neo4j", ...})

    async def process_visit(self, visit_data: dict) -> dict:
        """Full pipeline for a single patient visit."""
        patient = visit_data["patient"]
        current_symptoms = [s["name"] for s in visit_data.get("symptoms", [])]

        # Step 1 – Ingest
        visit_id = await self.ingestion.ingest_visit(visit_data)

        # Step 2 – Differential diagnosis
        differentials = await self.diagnosis.suggest_differentials(
            patient["name"], current_symptoms
        )

        # Step 3 – Assess evolution trajectory
        evolution = await self.evolution.assess_patient(
            patient["patient_id"], patient["name"]
        )

        # Step 4 – Fire alerts if needed
        alert = await self.alerts.check_and_alert(evolution)

        return {
            "visit_id": visit_id,
            "differentials": differentials,
            "evolution": evolution,
            "alert": alert,
        }

    async def query_patient_timeline(self, patient_name: str) -> list:
        """Free-text timeline query across all visits for a patient."""
        results = await cognee.search(
            query_text=f"Full chronological clinical timeline for {patient_name} including all visits, symptoms, diagnoses, and treatments",
            query_type=SearchType.GRAPH_COMPLETION,
        )
        return results

    async def cross_patient_insight(self, query: str) -> list:
        """
        Population-level query.
        E.g. 'Which patients with diabetes developed renal complications?'
        """
        return await cognee.search(
            query_text=query,
            query_type=SearchType.GRAPH_COMPLETION,
        )


# ─────────────────────────────────────────────
# 8.  SAMPLE DATA + DEMO RUN
# ─────────────────────────────────────────────

SAMPLE_VISIT_1 = {
    "patient": {
        "patient_id": "PT-00142",
        "name": "Elena Kovacs",
        "dob": "1978-03-15",
        "gender": "Female",
        "blood_type": "A+",
        "allergies": ["penicillin", "sulfonamides"],
        "chronic_conditions": ["Type 2 Diabetes", "Hypertension"],
    },
    "visit": {
        "visit_id": "VST-20260301-001",
        "visit_date": "2026-03-01",
        "visit_type": "outpatient",
        "ward": "Endocrinology",
        "attending_physician": "Dr. Patel",
        "chief_complaint": "Poorly controlled blood sugar and fatigue",
    },
    "symptoms": [
        {"name": "fatigue",         "severity": "moderate", "duration_days": 14},
        {"name": "polyuria",        "severity": "moderate", "duration_days": 10},
        {"name": "blurred vision",  "severity": "mild",     "duration_days": 5},
    ],
    "lab_results": [
        {"test_name": "HbA1c",       "value": 9.2,  "unit": "%",     "reference_range": "<7.0",        "is_abnormal": True},
        {"test_name": "Fasting Glucose", "value": 11.4, "unit": "mmol/L", "reference_range": "3.9-5.5", "is_abnormal": True},
        {"test_name": "eGFR",        "value": 62,   "unit": "mL/min","reference_range": ">60",         "is_abnormal": False},
        {"test_name": "Blood Pressure", "value": 148, "unit": "mmHg", "reference_range": "<130",       "is_abnormal": True},
    ],
    "diagnoses": [
        {"icd10_code": "E11.65", "description": "Type 2 Diabetes – poor glycaemic control", "confidence": 0.95, "status": "active"},
        {"icd10_code": "I10",    "description": "Essential Hypertension",                   "confidence": 0.90, "status": "chronic"},
    ],
    "treatments": [
        {"name": "Metformin",  "dosage": "1000mg BD",  "route": "oral", "start_date": "2026-03-01"},
        {"name": "Linagliptin","dosage": "5mg OD",     "route": "oral", "start_date": "2026-03-01"},
        {"name": "Amlodipine", "dosage": "10mg OD",    "route": "oral", "start_date": "2026-03-01"},
    ],
}

SAMPLE_VISIT_2 = {
    "patient": {
        "patient_id": "PT-00142",
        "name": "Elena Kovacs",
        "dob": "1978-03-15",
        "gender": "Female",
        "blood_type": "A+",
        "allergies": ["penicillin", "sulfonamides"],
        "chronic_conditions": ["Type 2 Diabetes", "Hypertension"],
    },
    "visit": {
        "visit_id": "VST-20260601-007",
        "visit_date": "2026-06-01",
        "visit_type": "emergency",
        "ward": "Acute Medicine",
        "attending_physician": "Dr. Nguyen",
        "chief_complaint": "Severe leg swelling, worsening kidney function",
    },
    "symptoms": [
        {"name": "peripheral oedema", "severity": "severe",   "duration_days": 7},
        {"name": "dyspnoea",           "severity": "moderate", "duration_days": 3},
        {"name": "oliguria",           "severity": "severe",   "duration_days": 2},
        {"name": "nausea",             "severity": "moderate", "duration_days": 4},
    ],
    "lab_results": [
        {"test_name": "eGFR",        "value": 34,   "unit": "mL/min","reference_range": ">60",    "is_abnormal": True},
        {"test_name": "Creatinine",  "value": 198,  "unit": "µmol/L","reference_range": "60-110", "is_abnormal": True},
        {"test_name": "HbA1c",       "value": 10.1, "unit": "%",     "reference_range": "<7.0",   "is_abnormal": True},
        {"test_name": "BNP",         "value": 620,  "unit": "pg/mL", "reference_range": "<100",   "is_abnormal": True},
        {"test_name": "Potassium",   "value": 5.8,  "unit": "mmol/L","reference_range": "3.5-5.0","is_abnormal": True},
    ],
    "diagnoses": [
        {"icd10_code": "N18.3", "description": "Diabetic Nephropathy – Stage 3 CKD",         "confidence": 0.88, "status": "active"},
        {"icd10_code": "I50.9", "description": "Heart Failure – new diagnosis",               "confidence": 0.82, "status": "active"},
        {"icd10_code": "E11.65","description": "Type 2 Diabetes – uncontrolled",             "confidence": 0.97, "status": "active"},
    ],
    "treatments": [
        {"name": "Furosemide", "dosage": "40mg IV BD",  "route": "IV",   "start_date": "2026-06-01"},
        {"name": "Dapagliflozin","dosage":"10mg OD",    "route": "oral", "start_date": "2026-06-01"},
        {"name": "Spironolactone","dosage":"25mg OD",   "route": "oral", "start_date": "2026-06-01"},
    ],
}


async def demo():
    """Run the full pipeline with two sequential visits to show learning."""
    pipeline = HospitalPipeline()
    await pipeline.setup()

    print("\\n" + "="*60)
    print("  HOSPITAL PATIENT SICKNESS TRACKING PIPELINE – DEMO")
    print("="*60)

    # ── Visit 1 ────────────────────────────────────────────────────
    print("\\n[PIPELINE] Processing Visit 1 (Outpatient – March 2026)...")
    result_1 = await pipeline.process_visit(SAMPLE_VISIT_1)
    print(f"  Trajectory : {result_1[\'evolution\'][\'trajectory\']}")
    print(f"  Severity   : {result_1[\'evolution\'][\'severity_score\']}")

    # ── Visit 2 (condition worsened) ───────────────────────────────
    print("\\n[PIPELINE] Processing Visit 2 (Emergency – June 2026)...")
    result_2 = await pipeline.process_visit(SAMPLE_VISIT_2)
    print(f"  Trajectory : {result_2[\'evolution\'][\'trajectory\']}")
    print(f"  Severity   : {result_2[\'evolution\'][\'severity_score\']}")

    # ── Retrieve full patient timeline ─────────────────────────────
    print("\\n[PIPELINE] Querying full patient timeline from knowledge graph...")
    timeline = await pipeline.query_patient_timeline("Elena Kovacs")
    for i, item in enumerate(timeline[:3], 1):
        print(f"  [{i}] {str(item)[:120]}...")

    # ── Cross-patient insight ──────────────────────────────────────
    print("\\n[PIPELINE] Cross-patient insight query...")
    insights = await pipeline.cross_patient_insight(
        "Which patients with diabetes have developed renal complications?"
    )
    for i, item in enumerate(insights[:3], 1):
        print(f"  [{i}] {str(item)[:120]}...")

    print("\\n[PIPELINE] Demo complete.")
    return result_1, result_2


if __name__ == "__main__":
    asyncio.run(demo())
'''

with open("/home/user/hospital_cognee_pipeline.py", "w") as f:
    f.write(pipeline_code)

print("Main pipeline written.")
