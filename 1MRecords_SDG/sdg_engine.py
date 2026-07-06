"""
Healthcare Synthetic Data Generation (SDG) Engine
===================================================
Generates 100 complex patient encounters linking:
  Clinical → Operational → Financial → HR → Supply Chain
  
Standards: FHIR R4, ICD-10-CM, CPT, LOINC, RxNorm, HIPAA Safe Harbor
Benchmarks: HEDIS 2025, CAHPS, ISO 7101, HIMSS AMAM/EMRAM
"""

import json, csv, uuid, random, math, os
from datetime import datetime, timedelta
from collections import OrderedDict
from pathlib import Path

random.seed(42)

BASE_DIR = Path.cwd()
FHIR_BUNDLE_FILE = BASE_DIR / 'fhir_bundle.json'
ENCOUNTERS_FILE = BASE_DIR / 'encounters_5domain.json'
ENCOUNTERS_FLAT = BASE_DIR / 'encounters_flat.csv'
STAFF_NURSES = BASE_DIR / 'staff_nurses.csv'
STAFF_SURGEONS = BASE_DIR / 'staff_surgeons.csv'
SANITY_CHECK = BASE_DIR / 'sanity_check.json'

# =============================================================================
# REFERENCE TERMINOLOGIES (Clinically Valid Codes)
# =============================================================================

ICD10_SURGICAL = [
    {"code": "K80.20", "display": "Calculus of gallbladder w/o obstruction", "category": "GI", "severity_weight": 0.4},
    {"code": "K35.80", "display": "Unspecified acute appendicitis", "category": "GI", "severity_weight": 0.5},
    {"code": "M17.11", "display": "Primary osteoarthritis, right knee", "category": "MSK", "severity_weight": 0.6},
    {"code": "M17.12", "display": "Primary osteoarthritis, left knee", "category": "MSK", "severity_weight": 0.6},
    {"code": "M16.11", "display": "Primary osteoarthritis, right hip", "category": "MSK", "severity_weight": 0.65},
    {"code": "I25.10", "display": "Atherosclerotic heart disease of native coronary artery", "category": "CV", "severity_weight": 0.8},
    {"code": "I63.9", "display": "Cerebral infarction, unspecified", "category": "CV", "severity_weight": 0.85},
    {"code": "C34.90", "display": "Malignant neoplasm of unspecified part of bronchus or lung", "category": "ONC", "severity_weight": 0.9},
    {"code": "C18.9", "display": "Malignant neoplasm of colon, unspecified", "category": "ONC", "severity_weight": 0.85},
    {"code": "E11.65", "display": "Type 2 DM with hyperglycemia", "category": "ENDO", "severity_weight": 0.55},
    {"code": "N20.0", "display": "Calculus of kidney", "category": "GU", "severity_weight": 0.35},
    {"code": "K40.90", "display": "Unilateral inguinal hernia w/o obstruction", "category": "GI", "severity_weight": 0.3},
    {"code": "J93.0", "display": "Spontaneous tension pneumothorax", "category": "PULM", "severity_weight": 0.75},
    {"code": "S72.001A", "display": "Fracture of unspecified part of neck of right femur", "category": "MSK", "severity_weight": 0.7},
    {"code": "L03.311", "display": "Cellulitis of abdominal wall", "category": "DERM", "severity_weight": 0.3},
]

CPT_PROCEDURES = {
    "GI":   [{"code": "47562", "display": "Laparoscopic cholecystectomy", "or_mins": 65, "kit": "LAP-CHOLE-KIT"},
             {"code": "44950", "display": "Appendectomy", "or_mins": 55, "kit": "APPY-KIT"},
             {"code": "49505", "display": "Inguinal hernia repair", "or_mins": 50, "kit": "HERNIA-KIT"}],
    "MSK":  [{"code": "27447", "display": "Total knee arthroplasty", "or_mins": 105, "kit": "TKA-KIT"},
             {"code": "27130", "display": "Total hip arthroplasty", "or_mins": 110, "kit": "THA-KIT"},
             {"code": "27236", "display": "Open treatment femoral fracture", "or_mins": 95, "kit": "ORIF-FEM-KIT"}],
    "CV":   [{"code": "33533", "display": "CABG using arterial graft, single", "or_mins": 210, "kit": "CABG-KIT"},
             {"code": "92928", "display": "Percutaneous coronary stent placement", "or_mins": 75, "kit": "PCI-KIT"}],
    "ONC":  [{"code": "32480", "display": "Lobectomy, lung", "or_mins": 180, "kit": "THORAC-KIT"},
             {"code": "44204", "display": "Laparoscopic partial colectomy", "or_mins": 150, "kit": "LAP-COLEC-KIT"}],
    "ENDO": [{"code": "43775", "display": "Laparoscopic sleeve gastrectomy", "or_mins": 90, "kit": "BARIAT-KIT"}],
    "GU":   [{"code": "52356", "display": "Lithotripsy with ureteroscopy", "or_mins": 45, "kit": "LITHO-KIT"}],
    "PULM": [{"code": "32551", "display": "Tube thoracostomy", "or_mins": 35, "kit": "CHEST-TUBE-KIT"}],
    "DERM": [{"code": "10180", "display": "Incision and drainage, complex", "or_mins": 30, "kit": "IND-KIT"}],
}

LOINC_LABS = [
    {"code": "4548-4",  "display": "Hemoglobin A1c",     "unit": "%",      "normal_low": 4.0, "normal_high": 5.6, "diabetic_high": 12.0},
    {"code": "2345-7",  "display": "Glucose [Mass/Vol]",  "unit": "mg/dL",  "normal_low": 70,  "normal_high": 100, "diabetic_high": 350},
    {"code": "2160-0",  "display": "Creatinine [Mass/Vol]","unit": "mg/dL", "normal_low": 0.6, "normal_high": 1.2, "diabetic_high": 3.5},
    {"code": "718-7",   "display": "Hemoglobin [Mass/Vol]","unit": "g/dL",  "normal_low": 12.0,"normal_high": 17.5,"diabetic_high": 17.5},
    {"code": "6690-2",  "display": "WBC [#/Vol]",         "unit": "10*3/uL","normal_low": 4.5, "normal_high": 11.0,"diabetic_high": 18.0},
    {"code": "2093-3",  "display": "Cholesterol [Mass/Vol]","unit": "mg/dL","normal_low": 125, "normal_high": 200, "diabetic_high": 320},
    {"code": "33762-6", "display": "NT-proBNP",           "unit": "pg/mL",  "normal_low": 0,   "normal_high": 125, "diabetic_high": 5000},
]

RXNORM_MEDS = {
    "GI":   [{"code": "316672", "display": "Ondansetron 4mg", "route": "IV"}],
    "MSK":  [{"code": "861467", "display": "Ketorolac 30mg", "route": "IV"}, {"code": "197696", "display": "Celecoxib 200mg", "route": "PO"}],
    "CV":   [{"code": "309362", "display": "Clopidogrel 75mg", "route": "PO"}, {"code": "197361", "display": "Atorvastatin 40mg", "route": "PO"}],
    "ONC":  [{"code": "1946840","display": "Pembrolizumab 100mg", "route": "IV"}],
    "ENDO": [{"code": "860975", "display": "Metformin 1000mg", "route": "PO"}, {"code": "261551", "display": "Insulin Glargine 100U/mL", "route": "SubQ"}],
    "GU":   [{"code": "197696", "display": "Tamsulosin 0.4mg", "route": "PO"}],
    "PULM": [{"code": "197696", "display": "Albuterol 2.5mg", "route": "INH"}],
    "DERM": [{"code": "197984", "display": "Cephalexin 500mg", "route": "PO"}],
    "GENERAL": [{"code": "313782", "display": "Acetaminophen 1000mg", "route": "PO"}, {"code": "1049502", "display": "Morphine 2mg", "route": "IV"}],
}

SUPPLY_KITS = {
    "LAP-CHOLE-KIT":  {"items": ["Trocar 12mm x2", "Trocar 5mm x2", "Endo-clip Applier", "Cautery Hook", "Endo-bag"], "unit_cost": 485.00, "reorder_point": 12, "lead_time_days": 5},
    "APPY-KIT":        {"items": ["Trocar 12mm x1", "Trocar 5mm x2", "Endo-stapler", "Endo-bag"], "unit_cost": 420.00, "reorder_point": 15, "lead_time_days": 4},
    "TKA-KIT":         {"items": ["Femoral Component", "Tibial Baseplate", "Polyethylene Insert", "Cement 40g x2", "Tourniquet"], "unit_cost": 6200.00, "reorder_point": 6, "lead_time_days": 12},
    "THA-KIT":         {"items": ["Acetabular Shell", "Femoral Stem", "Femoral Head 36mm", "Liner", "Cement 40g x2"], "unit_cost": 7100.00, "reorder_point": 6, "lead_time_days": 14},
    "CABG-KIT":        {"items": ["Cardioplegia Set", "Cannula Aortic", "Cannula Venous", "Saphenous Vein Tunneler", "Chest Tubes x3"], "unit_cost": 3400.00, "reorder_point": 8, "lead_time_days": 10},
    "PCI-KIT":         {"items": ["Guide Catheter 6F", "Guidewire .014", "Drug-Eluting Stent", "Inflation Device", "Y-Connector"], "unit_cost": 4800.00, "reorder_point": 10, "lead_time_days": 9},
    "THORAC-KIT":      {"items": ["Endo-stapler 60mm x4", "Trocar 12mm x3", "Specimen Bag", "Chest Tube 28F"], "unit_cost": 2800.00, "reorder_point": 7, "lead_time_days": 8},
    "LAP-COLEC-KIT":   {"items": ["Trocar 12mm x3", "Endo-stapler 60mm x5", "Vessel Sealer", "Specimen Bag"], "unit_cost": 3100.00, "reorder_point": 7, "lead_time_days": 8},
    "BARIAT-KIT":      {"items": ["Trocar 15mm x1", "Trocar 12mm x2", "Bougie 36F", "Endo-stapler 60mm x5", "Orogastric Tube"], "unit_cost": 2200.00, "reorder_point": 8, "lead_time_days": 7},
    "LITHO-KIT":       {"items": ["Ureteroscope Disposable", "Laser Fiber 200um", "Ureteral Access Sheath", "Basket Extractor"], "unit_cost": 1850.00, "reorder_point": 10, "lead_time_days": 9},
    "CHEST-TUBE-KIT":  {"items": ["Chest Tube 28F", "Pleur-evac System", "Trocar Introducer", "Suture Kit"], "unit_cost": 320.00, "reorder_point": 18, "lead_time_days": 3},
    "IND-KIT":         {"items": ["Scalpel #15", "Penrose Drain", "Packing Gauze", "Wound Vac Small"], "unit_cost": 185.00, "reorder_point": 20, "lead_time_days": 2},
    "HERNIA-KIT":      {"items": ["Polypropylene Mesh 15x15cm", "Tacker Device", "Trocar 12mm x2", "Trocar 5mm x1"], "unit_cost": 680.00, "reorder_point": 12, "lead_time_days": 6},
    "ORIF-FEM-KIT":    {"items": ["Cephalomedullary Nail", "Lag Screw", "Distal Locking Screws x2", "End Cap", "C-Arm Drape"], "unit_cost": 4500.00, "reorder_point": 6, "lead_time_days": 11},
}

UNITS = ["ICU", "MICU", "SICU", "Step-Down", "Med-Surg A", "Med-Surg B", "Ortho", "Cardiac", "Oncology", "General"]
PAYER_MIX = [("Medicare", 0.35), ("Medicaid", 0.20), ("BlueCross", 0.18), ("Aetna", 0.10), ("UnitedHealth", 0.08), ("Cigna", 0.05), ("Self-Pay", 0.04)]
NURSE_ROLES = ["RN", "RN", "RN", "LPN", "Charge RN"]
STATES = ["CA", "TX", "NY", "FL", "IL", "PA", "OH", "GA", "NC", "MI"]
RACE_ETHNICITY = [("White", 0.58), ("Black", 0.13), ("Hispanic", 0.19), ("Asian", 0.06), ("Other", 0.04)]
SEX = [("male", 0.48), ("female", 0.52)]
CAHPS_DIMENSIONS = ["nurse_communication", "doctor_communication", "responsiveness", "pain_management", "medication_communication", "discharge_info", "care_transition", "cleanliness", "quietness"]
INCIDENT_TYPES = ["Fall", "Medication Error", "Pressure Injury", "CAUTI", "CLABSI", "SSI", "Near-Miss", "Equipment Failure", "Delay in Care"]

def weighted_choice(items):
    vals, weights = zip(*items)
    return random.choices(vals, weights=weights, k=1)[0]

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def gen_uuid():
    return str(uuid.uuid4())

def gen_npi():
    return str(random.randint(1000000000, 9999999999))

def normal_clamp(mu, sigma, lo, hi):
    return round(clamp(random.gauss(mu, sigma), lo, hi), 1)

# =============================================================================
# ENCOUNTER GENERATOR
# =============================================================================

def generate_encounters(n=100):
    encounters = []
    base_date = datetime(2024, 1, 1)

    # Pre-generate a staff pool (50 nurses, 30 surgeons)
    staff_pool_nurses = []
    for i in range(50):
        tenure = max(0.5, random.gauss(6, 4))
        # Burnout correlates with tenure < 2 or > 12, and high shift intensity
        base_burnout = random.gauss(2.8, 0.9) if tenure < 2 or tenure > 12 else random.gauss(2.0, 0.7)
        staff_pool_nurses.append({
            "emp_id": f"NRS-{1000+i}",
            "role": random.choice(NURSE_ROLES),
            "tenure_years": round(tenure, 1),
            "burnout_exhaustion": round(clamp(base_burnout, 0, 6), 2),
            "burnout_cynicism": round(clamp(base_burnout * random.uniform(0.6, 1.1), 0, 6), 2),
            "unit": random.choice(UNITS),
            "fte": random.choice([0.8, 0.9, 1.0, 1.0, 1.0]),
        })

    staff_pool_surgeons = []
    for i in range(30):
        staff_pool_surgeons.append({
            "emp_id": f"SRG-{2000+i}",
            "npi": gen_npi(),
            "role": "Surgeon",
            "tenure_years": round(max(1, random.gauss(12, 6)), 1),
            "specialty": random.choice(["General Surgery", "Orthopedics", "Cardiothoracic", "Urology", "Neurosurgery"]),
        })

    for idx in range(n):
        enc_id = gen_uuid()
        patient_id = f"PAT-{10000 + idx}"
        
        # --- DEMOGRAPHICS (HIPAA Safe Harbor: year only, state-level, no names) ---
        age = int(clamp(random.gauss(62, 16), 18, 95))
        birth_year = 2024 - age
        sex = weighted_choice(SEX)
        race = weighted_choice(RACE_ETHNICITY)
        state = random.choice(STATES)

        # --- CLINICAL ---
        dx = random.choice(ICD10_SURGICAL)
        severity = dx["severity_weight"] + random.uniform(-0.1, 0.1)
        severity = clamp(severity, 0.1, 1.0)
        
        category = dx["category"]
        proc_list = CPT_PROCEDURES.get(category, CPT_PROCEDURES["GI"])
        proc = random.choice(proc_list)
        
        # Comorbidities: higher for older/sicker patients
        has_diabetes = random.random() < (0.15 + 0.005 * (age - 40)) if age > 40 else random.random() < 0.05
        has_hypertension = random.random() < (0.2 + 0.006 * (age - 40)) if age > 40 else random.random() < 0.08
        has_chf = random.random() < (severity * 0.15)
        
        comorbidity_codes = []
        if has_diabetes: comorbidity_codes.append({"code": "E11.9", "display": "Type 2 DM w/o complications"})
        if has_hypertension: comorbidity_codes.append({"code": "I10", "display": "Essential hypertension"})
        if has_chf: comorbidity_codes.append({"code": "I50.9", "display": "Heart failure, unspecified"})

        # Vitals: correlated with severity & comorbidities
        sbp = normal_clamp(130 + (20 if has_hypertension else 0), 15, 90, 200)
        dbp = normal_clamp(78 + (10 if has_hypertension else 0), 8, 50, 120)
        hr = normal_clamp(78 + severity * 15, 12, 50, 140)
        spo2 = normal_clamp(97 - severity * 4, 1.5, 85, 100)
        temp_f = normal_clamp(98.6 + severity * 0.5, 0.4, 97.0, 103.5)
        bmi = normal_clamp(28 + (4 if has_diabetes else 0), 5, 16, 55)
        rr = int(normal_clamp(16 + severity * 4, 2, 10, 35))

        # Labs: HEDIS-relevant
        labs = []
        for lab_def in LOINC_LABS:
            if lab_def["code"] == "4548-4":  # HbA1c
                if has_diabetes:
                    val = round(random.gauss(8.2, 1.5), 1)
                    val = clamp(val, 5.5, lab_def["diabetic_high"])
                    hedis_gap = val > 9.0  # HEDIS: HbA1c > 9% = poor control
                else:
                    val = round(random.gauss(5.2, 0.3), 1)
                    val = clamp(val, lab_def["normal_low"], 5.6)
                    hedis_gap = False
            elif lab_def["code"] == "33762-6":  # NT-proBNP
                if has_chf:
                    val = round(random.gauss(1800, 800), 0)
                    val = clamp(val, 200, 5000)
                else:
                    val = round(random.gauss(60, 30), 0)
                    val = clamp(val, 0, 300)
                hedis_gap = False
            else:
                if severity > 0.6:
                    val = round(random.gauss((lab_def["normal_high"] + lab_def["diabetic_high"]) / 2,
                                             (lab_def["diabetic_high"] - lab_def["normal_high"]) / 3), 1)
                else:
                    val = round(random.gauss((lab_def["normal_low"] + lab_def["normal_high"]) / 2,
                                             (lab_def["normal_high"] - lab_def["normal_low"]) / 4), 1)
                val = clamp(val, lab_def["normal_low"] * 0.7, lab_def["diabetic_high"])
                hedis_gap = False

            labs.append({
                "loinc_code": lab_def["code"],
                "display": lab_def["display"],
                "value": val,
                "unit": lab_def["unit"],
                "reference_range": f"{lab_def['normal_low']}-{lab_def['normal_high']}",
                "hedis_care_gap": hedis_gap,
            })

        # Medications
        meds_category = RXNORM_MEDS.get(category, []) + RXNORM_MEDS["GENERAL"]
        if has_diabetes:
            meds_category += RXNORM_MEDS["ENDO"]
        if has_hypertension:
            meds_category.append({"code": "104491", "display": "Lisinopril 10mg", "route": "PO"})
        encounter_meds = random.sample(meds_category, min(len(meds_category), random.randint(2, 5)))

        # Medication adherence (PDC) - lower for sicker/older
        med_adherence_pdc = round(clamp(random.gauss(0.82 - severity * 0.15, 0.12), 0.2, 1.0), 2)

        # 30-day readmission: correlated with severity, age, comorbidities
        readmission_prob = severity * 0.2 + (0.05 if age > 75 else 0) + len(comorbidity_codes) * 0.04 + (0.08 if med_adherence_pdc < 0.6 else 0)
        readmission_30d = random.random() < readmission_prob

        # --- OPERATIONAL ---
        admit_offset_days = random.randint(0, 364)
        admit_dt = base_date + timedelta(days=admit_offset_days, hours=random.randint(6, 22), minutes=random.randint(0, 59))
        triage_dt = admit_dt - timedelta(minutes=random.randint(15, 90))
        
        # OR scheduling
        or_start = admit_dt + timedelta(hours=random.randint(1, 36))
        base_or_mins = proc["or_mins"]
        actual_or_mins = int(clamp(random.gauss(base_or_mins, base_or_mins * 0.15), base_or_mins * 0.6, base_or_mins * 1.8))
        or_end = or_start + timedelta(minutes=actual_or_mins)
        or_turnover = int(clamp(random.gauss(35, 10), 15, 75))  # Minutes between cases

        # LOS: correlated with severity & procedure
        base_los = max(1, base_or_mins / 40)
        los_days = max(1, int(random.gauss(base_los + severity * 3, 1.5)))
        discharge_dt = admit_dt + timedelta(days=los_days, hours=random.randint(10, 16))

        bed_request_dt = admit_dt + timedelta(minutes=random.randint(5, 45))
        bed_assign_dt = bed_request_dt + timedelta(minutes=random.randint(10, 180))
        unit_assigned = random.choice(UNITS[:4]) if severity > 0.6 else random.choice(UNITS[4:])

        # Bed occupancy (unit-level daily snapshot proxy)
        bed_occupancy_pct = round(clamp(random.gauss(82, 8), 55, 100), 1)

        # --- STAFFING & QUALITY CORRELATION ---
        assigned_nurse = random.choice(staff_pool_nurses)
        assigned_surgeon = random.choice(staff_pool_surgeons)

        # Shift intensity: 8, 10, or 12-hour shifts
        shift_hours = random.choice([8, 10, 12, 12])
        patients_per_nurse = random.randint(3, 8)
        overtime_hours = max(0, round(random.gauss(2 if shift_hours == 12 else 0, 2), 1))

        # CROSS-DOMAIN CORRELATION: High patient:nurse ratio + high burnout → more incidents
        nurse_burnout = assigned_nurse["burnout_exhaustion"]
        incident_prob = 0.02 + (patients_per_nurse - 4) * 0.015 + (nurse_burnout - 2) * 0.02 + (0.02 if overtime_hours > 4 else 0)
        incident_prob = clamp(incident_prob, 0.01, 0.25)
        has_incident = random.random() < incident_prob
        incident = {
            "occurred": has_incident,
            "type": random.choice(INCIDENT_TYPES) if has_incident else None,
            "severity_level": random.choice(["Near-Miss", "Minor", "Moderate", "Major"]) if has_incident else None,
        }

        # Turnover risk: burnout + tenure + overtime
        turnover_base = (nurse_burnout / 6) * 0.4 + (0.2 if assigned_nurse["tenure_years"] < 2 else 0) + (overtime_hours / 20) * 0.2
        turnover_risk = round(clamp(turnover_base + random.gauss(0, 0.08), 0, 1), 3)

        # CAHPS simulation: inverse correlation with burnout & patient load
        cahps_scores = {}
        for dim in CAHPS_DIMENSIONS:
            base_score = 3.5 - nurse_burnout * 0.15 - (patients_per_nurse - 4) * 0.08
            cahps_scores[dim] = round(clamp(random.gauss(base_score, 0.4), 1, 5), 1)

        # --- FINANCIAL ---
        claim_id = f"CLM-{900000 + idx}"
        payer = weighted_choice(PAYER_MIX)
        
        # Charges: correlated with OR time, severity, supplies
        kit_id = proc["kit"]
        kit = SUPPLY_KITS[kit_id]
        supply_cost = kit["unit_cost"]
        
        base_charge = actual_or_mins * random.uniform(85, 140) + supply_cost * random.uniform(2.5, 4.0)
        facility_charge = round(los_days * random.uniform(1800, 3200), 2)
        submitted_charge = round(base_charge + facility_charge, 2)
        
        # Allowed amount: payer-specific discount
        discount_map = {"Medicare": 0.38, "Medicaid": 0.50, "BlueCross": 0.30, "Aetna": 0.28, "UnitedHealth": 0.32, "Cigna": 0.27, "Self-Pay": 0.0}
        discount = discount_map.get(payer, 0.30)
        allowed_amt = round(submitted_charge * (1 - discount), 2)
        patient_copay = round(allowed_amt * random.uniform(0.05, 0.20), 2) if payer != "Self-Pay" else allowed_amt

        # Fraud indicators
        fraud_upcoding = random.random() < 0.04  # ~4% baseline
        fraud_duplicate = random.random() < 0.015
        fraud_unbundling = random.random() < 0.02
        # If upcoding, inflate submitted charge
        if fraud_upcoding:
            submitted_charge = round(submitted_charge * random.uniform(1.4, 2.2), 2)

        drg_weight = round(severity * 1.8 + random.uniform(0.3, 0.8), 4)

        # --- SUPPLY CHAIN ---
        item_id = f"SKU-{kit_id}"
        reorder_point = kit["reorder_point"]
        current_stock = random.randint(2, 40)
        lead_time_days = kit["lead_time_days"]
        expiration_date = (or_start + timedelta(days=random.randint(30, 730))).strftime("%Y-%m-%d")
        stockout_risk = current_stock <= reorder_point
        
        # Predictive demand: link to surgical schedule volume
        weekly_procedure_volume = random.randint(3, 18)
        projected_demand_4wk = weekly_procedure_volume * 4
        days_of_supply = round(current_stock / max(1, weekly_procedure_volume / 7), 1)

        # --- ISO 7101: PDSA Quality Cycle Stub ---
        pdsa_cycle = None
        if has_incident:
            pdsa_cycle = {
                "cycle_id": f"PDSA-{random.randint(1000,9999)}",
                "plan": f"Address {incident['type']} on {unit_assigned}",
                "do": "Implement targeted intervention protocol",
                "study": "Measure incident rate over next 30 days",
                "act": "Standardize if effective, else revise",
                "status": random.choice(["Planning", "In Progress", "Complete"]),
            }

        # --- HIMSS EMRAM Proxy ---
        emram_stage = random.choices([5, 6, 7], weights=[0.3, 0.5, 0.2], k=1)[0]

        # --- ASSEMBLE ENCOUNTER ---
        encounter = OrderedDict({
            "encounter_id": enc_id,
            "patient": {
                "patient_id": patient_id,
                "birth_year": birth_year,
                "age_at_encounter": age,
                "sex": sex,
                "race_ethnicity": race,
                "state": state,
            },
            "clinical": {
                "primary_diagnosis": {"icd10_code": dx["code"], "display": dx["display"], "category": category},
                "comorbidities": comorbidity_codes,
                "severity_index": round(severity, 3),
                "vitals": {
                    "systolic_bp_mmhg": sbp, "diastolic_bp_mmhg": dbp, "heart_rate_bpm": hr,
                    "spo2_pct": spo2, "temperature_f": temp_f, "bmi": bmi, "respiratory_rate": rr,
                },
                "labs": labs,
                "medications": encounter_meds,
                "medication_adherence_pdc": med_adherence_pdc,
                "readmission_30d_flag": readmission_30d,
            },
            "operational": {
                "triage_timestamp": triage_dt.isoformat(),
                "admit_timestamp": admit_dt.isoformat(),
                "bed_request_time": bed_request_dt.isoformat(),
                "bed_assign_time": bed_assign_dt.isoformat(),
                "unit_assigned": unit_assigned,
                "bed_occupancy_pct": bed_occupancy_pct,
                "procedure": {
                    "cpt_code": proc["code"], "display": proc["display"],
                    "or_start": or_start.isoformat(), "or_end": or_end.isoformat(),
                    "actual_or_minutes": actual_or_mins, "or_turnover_minutes": or_turnover,
                },
                "los_days": los_days,
                "discharge_timestamp": discharge_dt.isoformat(),
                "safety_incident": incident,
            },
            "financial": {
                "claim_id": claim_id,
                "payer": payer,
                "npi_billing_surgeon": assigned_surgeon["npi"],
                "cpt_billed": proc["code"],
                "drg_weight": drg_weight,
                "submitted_charge_usd": submitted_charge,
                "allowed_amount_usd": allowed_amt,
                "patient_responsibility_usd": patient_copay,
                "fraud_indicators": {
                    "upcoding_flag": fraud_upcoding,
                    "duplicate_claim_flag": fraud_duplicate,
                    "unbundling_flag": fraud_unbundling,
                },
            },
            "human_resources": {
                "attending_nurse": {
                    "emp_id": assigned_nurse["emp_id"],
                    "role": assigned_nurse["role"],
                    "unit": assigned_nurse["unit"],
                    "tenure_years": assigned_nurse["tenure_years"],
                    "fte": assigned_nurse["fte"],
                },
                "attending_surgeon": {
                    "emp_id": assigned_surgeon["emp_id"],
                    "specialty": assigned_surgeon["specialty"],
                },
                "shift_hours": shift_hours,
                "patients_per_nurse_ratio": patients_per_nurse,
                "overtime_hours": overtime_hours,
                "burnout_score_mbi": {
                    "exhaustion": assigned_nurse["burnout_exhaustion"],
                    "cynicism": assigned_nurse["burnout_cynicism"],
                },
                "turnover_risk_index": turnover_risk,
                "cahps_survey_scores": cahps_scores,
            },
            "supply_chain": {
                "surgical_kit_id": item_id,
                "kit_name": kit_id,
                "kit_contents": kit["items"],
                "unit_cost_usd": supply_cost,
                "current_stock_units": current_stock,
                "reorder_point": reorder_point,
                "lead_time_days": lead_time_days,
                "expiration_date": expiration_date,
                "stockout_risk_flag": stockout_risk,
                "weekly_procedure_volume": weekly_procedure_volume,
                "projected_demand_4wk": projected_demand_4wk,
                "days_of_supply": days_of_supply,
            },
            "quality_standards": {
                "hedis_2025": {
                    "hba1c_testing_compliant": has_diabetes and any(l["loinc_code"] == "4548-4" for l in labs),
                    "hba1c_poor_control_flag": any(l.get("hedis_care_gap", False) for l in labs),
                },
                "pdsa_cycle": pdsa_cycle,
                "himss_emram_stage": emram_stage,
            },
        })
        encounters.append(encounter)

    return encounters, staff_pool_nurses, staff_pool_surgeons


# =============================================================================
# FHIR BUNDLE BUILDER
# =============================================================================

def build_fhir_bundle(encounters):
    bundle = {
        "resourceType": "Bundle",
        "id": gen_uuid(),
        "type": "collection",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "meta": {
            "profile": ["http://hl7.org/fhir/StructureDefinition/Bundle"],
            "tag": [{"system": "urn:sdg-engine", "code": "synthetic", "display": "Synthetic Data - Not for Clinical Use"}],
        },
        "entry": [],
    }

    for enc in encounters:
        p = enc["patient"]
        c = enc["clinical"]
        o = enc["operational"]
        f = enc["financial"]

        # FHIR Patient
        patient_resource = {
            "fullUrl": f"urn:uuid:{gen_uuid()}",
            "resource": {
                "resourceType": "Patient",
                "id": p["patient_id"],
                "meta": {"profile": ["http://hl7.org/fhir/us/core/StructureDefinition/us-core-patient"]},
                "identifier": [{"system": "urn:sdg:patient", "value": p["patient_id"]}],
                "gender": p["sex"],
                "birthDate": str(p["birth_year"]),
                "address": [{"state": p["state"]}],
                "extension": [
                    {"url": "http://hl7.org/fhir/us/core/StructureDefinition/us-core-race",
                     "valueString": p["race_ethnicity"]},
                ],
            },
        }
        bundle["entry"].append(patient_resource)

        # FHIR Encounter
        encounter_resource = {
            "fullUrl": f"urn:uuid:{gen_uuid()}",
            "resource": {
                "resourceType": "Encounter",
                "id": enc["encounter_id"],
                "status": "finished",
                "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "IMP", "display": "inpatient encounter"},
                "subject": {"reference": f"Patient/{p['patient_id']}"},
                "period": {"start": o["admit_timestamp"], "end": o["discharge_timestamp"]},
                "length": {"value": o["los_days"], "unit": "days"},
                "diagnosis": [
                    {"condition": {"reference": f"Condition/{c['primary_diagnosis']['icd10_code']}"},
                     "use": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/diagnosis-role", "code": "billing"}]}}
                ],
                "location": [{"location": {"display": o["unit_assigned"]}, "period": {"start": o["bed_assign_time"]}}],
            },
        }
        bundle["entry"].append(encounter_resource)

        # FHIR Condition
        condition_resource = {
            "fullUrl": f"urn:uuid:{gen_uuid()}",
            "resource": {
                "resourceType": "Condition",
                "id": gen_uuid(),
                "subject": {"reference": f"Patient/{p['patient_id']}"},
                "code": {"coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm", "code": c["primary_diagnosis"]["icd10_code"], "display": c["primary_diagnosis"]["display"]}]},
                "clinicalStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]},
            },
        }
        bundle["entry"].append(condition_resource)

        # FHIR Observations (vitals + labs)
        for lab in c["labs"]:
            obs = {
                "fullUrl": f"urn:uuid:{gen_uuid()}",
                "resource": {
                    "resourceType": "Observation",
                    "id": gen_uuid(),
                    "status": "final",
                    "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]}],
                    "code": {"coding": [{"system": "http://loinc.org", "code": lab["loinc_code"], "display": lab["display"]}]},
                    "subject": {"reference": f"Patient/{p['patient_id']}"},
                    "encounter": {"reference": f"Encounter/{enc['encounter_id']}"},
                    "valueQuantity": {"value": lab["value"], "unit": lab["unit"]},
                    "referenceRange": [{"text": lab["reference_range"]}],
                },
            }
            bundle["entry"].append(obs)

        # FHIR Procedure
        proc_resource = {
            "fullUrl": f"urn:uuid:{gen_uuid()}",
            "resource": {
                "resourceType": "Procedure",
                "id": gen_uuid(),
                "status": "completed",
                "code": {"coding": [{"system": "http://www.ama-assn.org/go/cpt", "code": o["procedure"]["cpt_code"], "display": o["procedure"]["display"]}]},
                "subject": {"reference": f"Patient/{p['patient_id']}"},
                "encounter": {"reference": f"Encounter/{enc['encounter_id']}"},
                "performedPeriod": {"start": o["procedure"]["or_start"], "end": o["procedure"]["or_end"]},
            },
        }
        bundle["entry"].append(proc_resource)

        # FHIR Claim
        claim_resource = {
            "fullUrl": f"urn:uuid:{gen_uuid()}",
            "resource": {
                "resourceType": "Claim",
                "id": f["claim_id"],
                "status": "active",
                "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/claim-type", "code": "institutional"}]},
                "patient": {"reference": f"Patient/{p['patient_id']}"},
                "provider": {"identifier": {"system": "http://hl7.org/fhir/sid/us-npi", "value": f["npi_billing_surgeon"]}},
                "insurance": [{"coverage": {"display": f["payer"]}}],
                "total": {"value": f["submitted_charge_usd"], "currency": "USD"},
                "item": [
                    {"sequence": 1,
                     "productOrService": {"coding": [{"system": "http://www.ama-assn.org/go/cpt", "code": f["cpt_billed"]}]},
                     "unitPrice": {"value": f["submitted_charge_usd"], "currency": "USD"}}
                ],
            },
        }
        bundle["entry"].append(claim_resource)

        # FHIR MedicationRequest (sample)
        for med in c["medications"][:2]:
            med_resource = {
                "fullUrl": f"urn:uuid:{gen_uuid()}",
                "resource": {
                    "resourceType": "MedicationRequest",
                    "id": gen_uuid(),
                    "status": "active",
                    "intent": "order",
                    "medicationCodeableConcept": {"coding": [{"system": "http://www.nlm.nih.gov/research/umls/rxnorm", "code": med["code"], "display": med["display"]}]},
                    "subject": {"reference": f"Patient/{p['patient_id']}"},
                    "encounter": {"reference": f"Encounter/{enc['encounter_id']}"},
                },
            }
            bundle["entry"].append(med_resource)

    return bundle


# =============================================================================
# FLAT CSV EXPORTER
# =============================================================================

def export_csv(encounters, filepath):
    rows = []
    for enc in encounters:
        p = enc["patient"]
        c = enc["clinical"]
        o = enc["operational"]
        f = enc["financial"]
        h = enc["human_resources"]
        s = enc["supply_chain"]
        q = enc["quality_standards"]

        hba1c_val = next((l["value"] for l in c["labs"] if l["loinc_code"] == "4548-4"), None)
        glucose_val = next((l["value"] for l in c["labs"] if l["loinc_code"] == "2345-7"), None)
        creatinine_val = next((l["value"] for l in c["labs"] if l["loinc_code"] == "2160-0"), None)
        wbc_val = next((l["value"] for l in c["labs"] if l["loinc_code"] == "6690-2"), None)
        nt_probnp_val = next((l["value"] for l in c["labs"] if l["loinc_code"] == "33762-6"), None)

        row = OrderedDict({
            # Patient
            "patient_id": p["patient_id"],
            "birth_year": p["birth_year"],
            "age": p["age_at_encounter"],
            "sex": p["sex"],
            "race_ethnicity": p["race_ethnicity"],
            "state": p["state"],
            # Clinical
            "encounter_id": enc["encounter_id"],
            "icd10_code": c["primary_diagnosis"]["icd10_code"],
            "diagnosis_display": c["primary_diagnosis"]["display"],
            "diagnosis_category": c["primary_diagnosis"]["category"],
            "severity_index": c["severity_index"],
            "comorbidity_count": len(c["comorbidities"]),
            "has_diabetes": any(cx["code"] == "E11.9" for cx in c["comorbidities"]),
            "has_hypertension": any(cx["code"] == "I10" for cx in c["comorbidities"]),
            "has_chf": any(cx["code"] == "I50.9" for cx in c["comorbidities"]),
            "sbp_mmhg": c["vitals"]["systolic_bp_mmhg"],
            "dbp_mmhg": c["vitals"]["diastolic_bp_mmhg"],
            "heart_rate_bpm": c["vitals"]["heart_rate_bpm"],
            "spo2_pct": c["vitals"]["spo2_pct"],
            "temperature_f": c["vitals"]["temperature_f"],
            "bmi": c["vitals"]["bmi"],
            "respiratory_rate": c["vitals"]["respiratory_rate"],
            "hba1c_pct": hba1c_val,
            "glucose_mg_dl": glucose_val,
            "creatinine_mg_dl": creatinine_val,
            "wbc_10e3_ul": wbc_val,
            "nt_probnp_pg_ml": nt_probnp_val,
            "medication_adherence_pdc": c["medication_adherence_pdc"],
            "readmission_30d_flag": int(c["readmission_30d_flag"]),
            # Operational
            "triage_timestamp": o["triage_timestamp"],
            "admit_timestamp": o["admit_timestamp"],
            "bed_request_time": o["bed_request_time"],
            "bed_assign_time": o["bed_assign_time"],
            "unit_assigned": o["unit_assigned"],
            "bed_occupancy_pct": o["bed_occupancy_pct"],
            "cpt_code": o["procedure"]["cpt_code"],
            "procedure_display": o["procedure"]["display"],
            "or_start": o["procedure"]["or_start"],
            "or_end": o["procedure"]["or_end"],
            "actual_or_minutes": o["procedure"]["actual_or_minutes"],
            "or_turnover_minutes": o["procedure"]["or_turnover_minutes"],
            "los_days": o["los_days"],
            "discharge_timestamp": o["discharge_timestamp"],
            "safety_incident_flag": int(o["safety_incident"]["occurred"]),
            "incident_type": o["safety_incident"]["type"],
            "incident_severity": o["safety_incident"]["severity_level"],
            # Financial
            "claim_id": f["claim_id"],
            "payer": f["payer"],
            "npi_billing": f["npi_billing_surgeon"],
            "drg_weight": f["drg_weight"],
            "submitted_charge_usd": f["submitted_charge_usd"],
            "allowed_amount_usd": f["allowed_amount_usd"],
            "patient_responsibility_usd": f["patient_responsibility_usd"],
            "fraud_upcoding_flag": int(f["fraud_indicators"]["upcoding_flag"]),
            "fraud_duplicate_flag": int(f["fraud_indicators"]["duplicate_claim_flag"]),
            "fraud_unbundling_flag": int(f["fraud_indicators"]["unbundling_flag"]),
            # HR
            "nurse_emp_id": h["attending_nurse"]["emp_id"],
            "nurse_role": h["attending_nurse"]["role"],
            "nurse_unit": h["attending_nurse"]["unit"],
            "nurse_tenure_years": h["attending_nurse"]["tenure_years"],
            "nurse_fte": h["attending_nurse"]["fte"],
            "surgeon_emp_id": h["attending_surgeon"]["emp_id"],
            "surgeon_specialty": h["attending_surgeon"]["specialty"],
            "shift_hours": h["shift_hours"],
            "patients_per_nurse_ratio": h["patients_per_nurse_ratio"],
            "overtime_hours": h["overtime_hours"],
            "burnout_exhaustion_mbi": h["burnout_score_mbi"]["exhaustion"],
            "burnout_cynicism_mbi": h["burnout_score_mbi"]["cynicism"],
            "turnover_risk_index": h["turnover_risk_index"],
            "cahps_nurse_communication": h["cahps_survey_scores"]["nurse_communication"],
            "cahps_doctor_communication": h["cahps_survey_scores"]["doctor_communication"],
            "cahps_responsiveness": h["cahps_survey_scores"]["responsiveness"],
            "cahps_pain_management": h["cahps_survey_scores"]["pain_management"],
            "cahps_discharge_info": h["cahps_survey_scores"]["discharge_info"],
            "cahps_care_transition": h["cahps_survey_scores"]["care_transition"],
            "cahps_cleanliness": h["cahps_survey_scores"]["cleanliness"],
            "cahps_quietness": h["cahps_survey_scores"]["quietness"],
            # Supply Chain
            "surgical_kit_id": s["surgical_kit_id"],
            "kit_name": s["kit_name"],
            "kit_unit_cost_usd": s["unit_cost_usd"],
            "kit_current_stock": s["current_stock_units"],
            "kit_reorder_point": s["reorder_point"],
            "kit_lead_time_days": s["lead_time_days"],
            "kit_expiration_date": s["expiration_date"],
            "stockout_risk_flag": int(s["stockout_risk_flag"]),
            "weekly_procedure_volume": s["weekly_procedure_volume"],
            "projected_demand_4wk": s["projected_demand_4wk"],
            "days_of_supply": s["days_of_supply"],
            # Quality
            "hedis_hba1c_tested": int(q["hedis_2025"]["hba1c_testing_compliant"]),
            "hedis_hba1c_poor_control": int(q["hedis_2025"]["hba1c_poor_control_flag"]),
            "pdsa_cycle_id": q["pdsa_cycle"]["cycle_id"] if q["pdsa_cycle"] else None,
            "himss_emram_stage": q["himss_emram_stage"],
        })
        rows.append(row)

    with open(filepath, "w", newline="") as csvf:
        writer = csv.DictWriter(csvf, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


# =============================================================================
# STATISTICAL SANITY CHECKS
# =============================================================================

def run_sanity_checks(encounters):
    results = {}
    ages = [e["patient"]["age_at_encounter"] for e in encounters]
    severities = [e["clinical"]["severity_index"] for e in encounters]
    los = [e["operational"]["los_days"] for e in encounters]
    charges = [e["financial"]["submitted_charge_usd"] for e in encounters]
    burnouts = [e["human_resources"]["burnout_score_mbi"]["exhaustion"] for e in encounters]
    readmits = [e["clinical"]["readmission_30d_flag"] for e in encounters]
    incidents = [e["operational"]["safety_incident"]["occurred"] for e in encounters]
    ratios = [e["human_resources"]["patients_per_nurse_ratio"] for e in encounters]
    fraud_flags = [e["financial"]["fraud_indicators"]["upcoding_flag"] for e in encounters]

    def stats(arr, label):
        arr_f = [float(x) for x in arr]
        n = len(arr_f)
        mu = sum(arr_f) / n
        var = sum((x - mu) ** 2 for x in arr_f) / n
        sd = math.sqrt(var)
        return {"label": label, "n": n, "mean": round(mu, 2), "std": round(sd, 2),
                "min": round(min(arr_f), 2), "max": round(max(arr_f), 2)}

    results["demographics"] = stats(ages, "Age")
    results["severity"] = stats(severities, "Severity Index")
    results["los"] = stats(los, "LOS (days)")
    results["charges"] = stats(charges, "Submitted Charges ($)")
    results["burnout"] = stats(burnouts, "Burnout Exhaustion (MBI)")
    results["readmission_rate"] = round(sum(readmits) / len(readmits), 3)
    results["incident_rate"] = round(sum(incidents) / len(incidents), 3)
    results["fraud_upcoding_rate"] = round(sum(fraud_flags) / len(fraud_flags), 3)

    # Cross-domain correlation check: high ratio → more incidents
    high_ratio = [e for e in encounters if e["human_resources"]["patients_per_nurse_ratio"] >= 6]
    low_ratio = [e for e in encounters if e["human_resources"]["patients_per_nurse_ratio"] <= 4]
    if high_ratio and low_ratio:
        inc_high = sum(1 for e in high_ratio if e["operational"]["safety_incident"]["occurred"]) / len(high_ratio)
        inc_low = sum(1 for e in low_ratio if e["operational"]["safety_incident"]["occurred"]) / len(low_ratio)
        results["correlation_check_staffing_incidents"] = {
            "high_patient_ratio_incident_rate": round(inc_high, 3),
            "low_patient_ratio_incident_rate": round(inc_low, 3),
            "direction_valid": inc_high >= inc_low,
        }

    # HEDIS check: diabetic patients should have HbA1c tested
    diabetics = [e for e in encounters if any(cx["code"] == "E11.9" for cx in e["clinical"]["comorbidities"])]
    if diabetics:
        tested = sum(1 for e in diabetics if e["quality_standards"]["hedis_2025"]["hba1c_testing_compliant"])
        results["hedis_hba1c_compliance"] = {"diabetic_count": len(diabetics), "tested": tested, "rate": round(tested / len(diabetics), 3)}

    return results


# =============================================================================
# MAIN EXECUTION
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("  Healthcare SDG Engine - Generating 100 Complex Encounters")
    print("=" * 70)

    encounters, nurses, surgeons = generate_encounters(100)

    # JSON FHIR Bundle
    fhir_bundle = build_fhir_bundle(encounters)
    fhir_path = FHIR_BUNDLE_FILE
    with open(fhir_path, "w") as jf:
        json.dump(fhir_bundle, jf, indent=2)
    print(f"\n[OK] FHIR Bundle: {fhir_path} ({len(fhir_bundle['entry'])} resources)")

    # Raw encounter JSON (full 5-domain linked data)
    raw_path = ENCOUNTERS_FILE
    with open(raw_path, "w") as jf:
        json.dump(encounters, jf, indent=2, default=str)
    print(f"[OK] 5-Domain JSON: {raw_path}")

    # Flat CSV
    csv_path = ENCOUNTERS_FLAT
    n_rows = export_csv(encounters, csv_path)
    print(f"[OK] Flat CSV: {csv_path} ({n_rows} rows)")

    # Staff roster CSVs
    nurse_csv = STAFF_NURSES
    with open(nurse_csv, "w", newline="") as nf:
        w = csv.DictWriter(nf, fieldnames=nurses[0].keys())
        w.writeheader()
        w.writerows(nurses)
    print(f"[OK] Nurse Roster: {nurse_csv} ({len(nurses)} staff)")

    surgeon_csv = STAFF_SURGEONS
    with open(surgeon_csv, "w", newline="") as sf:
        w = csv.DictWriter(sf, fieldnames=surgeons[0].keys())
        w.writeheader()
        w.writerows(surgeons)
    print(f"[OK] Surgeon Roster: {surgeon_csv} ({len(surgeons)} staff)")

    # Sanity checks
    print("\n" + "=" * 70)
    print("  STATISTICAL SANITY CHECKS")
    print("=" * 70)
    checks = run_sanity_checks(encounters)
    checks_path = SANITY_CHECK
    with open(checks_path, "w") as cf:
        json.dump(checks, cf, indent=2)

    for key, val in checks.items():
        if isinstance(val, dict) and "mean" in val:
            print(f"  {val['label']:30s} | μ={val['mean']:>10} σ={val['std']:>8} [{val['min']}, {val['max']}]")
        elif isinstance(val, dict):
            print(f"  {key}: {json.dumps(val)}")
        else:
            print(f"  {key}: {val}")

    print("\n[DONE] All files generated successfully.")