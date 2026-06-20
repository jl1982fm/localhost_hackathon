
# Write the medical ontology (RDF/XML) that cognee.cognify() will use
ontology_xml = '''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE rdf:RDF [
  <!ENTITY owl "http://www.w3.org/2002/07/owl#" >
  <!ENTITY xsd "http://www.w3.org/2001/XMLSchema#" >
  <!ENTITY rdfs "http://www.w3.org/2000/01/rdf-schema#" >
  <!ENTITY rdf "http://www.w3.org/1999/02/22-rdf-syntax-ns#" >
]>
<!--
  medical_ontology.owl
  Hospital Patient Sickness Tracking – domain ontology for cognee
  Classes and properties used to ground the knowledge graph extraction.
-->
<rdf:RDF
  xmlns:owl  ="http://www.w3.org/2002/07/owl#"
  xmlns:rdf  ="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
  xmlns:rdfs ="http://www.w3.org/2000/01/rdf-schema#"
  xmlns:xsd  ="http://www.w3.org/2001/XMLSchema#"
  xmlns:med  ="http://hospital.onto/medical#">

  <!-- ═══════════════ CLASSES ═══════════════ -->

  <owl:Class rdf:about="med:Patient">
    <rdfs:label>Patient</rdfs:label>
    <rdfs:comment>A hospital patient with demographic and clinical attributes.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:ClinicalVisit">
    <rdfs:label>Clinical Visit</rdfs:label>
    <rdfs:comment>A single encounter between a patient and healthcare provider.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:Symptom">
    <rdfs:label>Symptom</rdfs:label>
    <rdfs:comment>A clinical symptom reported by or observed in the patient.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:Diagnosis">
    <rdfs:label>Diagnosis</rdfs:label>
    <rdfs:comment>A clinical diagnosis with ICD-10 code assigned to the patient.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:LabResult">
    <rdfs:label>Laboratory Result</rdfs:label>
    <rdfs:comment>A quantitative or qualitative result from a clinical test.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:Treatment">
    <rdfs:label>Treatment</rdfs:label>
    <rdfs:comment>A prescribed medication or therapeutic intervention.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:EvolutionMarker">
    <rdfs:label>Evolution Marker</rdfs:label>
    <rdfs:comment>Agent-generated snapshot of the patient disease trajectory.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:Physician">
    <rdfs:label>Physician</rdfs:label>
    <rdfs:comment>A medical doctor attending to patients.</rdfs:comment>
  </owl:Class>

  <owl:Class rdf:about="med:Ward">
    <rdfs:label>Hospital Ward</rdfs:label>
    <rdfs:comment>A department or unit within the hospital.</rdfs:comment>
  </owl:Class>

  <!-- ═══════════════ OBJECT PROPERTIES ═══════════════ -->

  <owl:ObjectProperty rdf:about="med:hasVisit">
    <rdfs:domain rdf:resource="med:Patient"/>
    <rdfs:range  rdf:resource="med:ClinicalVisit"/>
    <rdfs:label>has visit</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:presentsSymptom">
    <rdfs:domain rdf:resource="med:ClinicalVisit"/>
    <rdfs:range  rdf:resource="med:Symptom"/>
    <rdfs:label>presents symptom</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:hasLabResult">
    <rdfs:domain rdf:resource="med:ClinicalVisit"/>
    <rdfs:range  rdf:resource="med:LabResult"/>
    <rdfs:label>has lab result</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:leadsToDiagnosis">
    <rdfs:domain rdf:resource="med:Symptom"/>
    <rdfs:range  rdf:resource="med:Diagnosis"/>
    <rdfs:label>leads to diagnosis</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:supportsDiagnosis">
    <rdfs:domain rdf:resource="med:LabResult"/>
    <rdfs:range  rdf:resource="med:Diagnosis"/>
    <rdfs:label>supports diagnosis</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:treatedWith">
    <rdfs:domain rdf:resource="med:Diagnosis"/>
    <rdfs:range  rdf:resource="med:Treatment"/>
    <rdfs:label>treated with</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:hasEvolutionMarker">
    <rdfs:domain rdf:resource="med:Patient"/>
    <rdfs:range  rdf:resource="med:EvolutionMarker"/>
    <rdfs:label>has evolution marker</rdfs:label>
  </owl:ObjectProperty>

  <owl:ObjectProperty rdf:about="med:attendedBy">
    <rdfs:domain rdf:resource="med:ClinicalVisit"/>
    <rdfs:range  rdf:resource="med:Physician"/>
    <rdfs:label>attended by</rdfs:label>
  </owl:ObjectProperty>

  <!-- ═══════════════ DATATYPE PROPERTIES ═══════════════ -->

  <owl:DatatypeProperty rdf:about="med:icd10Code">
    <rdfs:domain rdf:resource="med:Diagnosis"/>
    <rdfs:range  rdf:resource="xsd:string"/>
    <rdfs:label>ICD-10 code</rdfs:label>
  </owl:DatatypeProperty>

  <owl:DatatypeProperty rdf:about="med:severityScore">
    <rdfs:domain rdf:resource="med:EvolutionMarker"/>
    <rdfs:range  rdf:resource="xsd:float"/>
    <rdfs:label>severity score (0–10)</rdfs:label>
  </owl:DatatypeProperty>

  <owl:DatatypeProperty rdf:about="med:isAbnormal">
    <rdfs:domain rdf:resource="med:LabResult"/>
    <rdfs:range  rdf:resource="xsd:boolean"/>
    <rdfs:label>is abnormal result</rdfs:label>
  </owl:DatatypeProperty>

  <owl:DatatypeProperty rdf:about="med:trajectory">
    <rdfs:domain rdf:resource="med:EvolutionMarker"/>
    <rdfs:range  rdf:resource="xsd:string"/>
    <rdfs:label>disease trajectory (improving/stable/worsening/critical)</rdfs:label>
  </owl:DatatypeProperty>

</rdf:RDF>
'''

with open("/home/user/medical_ontology.owl", "w") as f:
    f.write(ontology_xml)
print("Ontology written.")
