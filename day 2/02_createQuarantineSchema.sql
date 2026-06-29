/*
================================================================================
02_createQuarantineSchema.sql
================================================================================
Creates the three quarantine tables and the consolidated quality view.

quarantine schema is NEVER truncated — it is a permanent, append-only
archive of every row that failed any pipeline quality contract, across
all batches. The DQ team has SELECT-only access; the ETL account has
INSERT-only (no DELETE or TRUNCATE).

Target  : SQL Server 2019+ / Azure SQL Database
================================================================================
*/

-- ── PYTHON PRE-LOAD REJECTS ───────────────────────────────────────────────────
-- Rows that failed structural Python validation before touching SQL Server.
CREATE TABLE quarantine.python_preload_rejects (
    quarantine_id       BIGINT          NOT NULL
                            CONSTRAINT pk_python_rejects PRIMARY KEY IDENTITY,
    batch_id            UNIQUEIDENTIFIER NOT NULL,
    source_line_number  BIGINT          NOT NULL,
    reject_reason       NVARCHAR(500)   NOT NULL,
    raw_row             NVARCHAR(MAX)   NULL,
    quarantined_at      DATETIME2(0)    NOT NULL
                            CONSTRAINT df_py_reject_ts DEFAULT SYSUTCDATETIME()
);
GO

CREATE NONCLUSTERED INDEX ix_py_rejects_batch
    ON quarantine.python_preload_rejects (batch_id);
GO


-- ── BRONZE REJECTS ────────────────────────────────────────────────────────────
-- Rows that failed Bronze type casting or CHECK constraints.
-- All 92 source columns retained as NVARCHAR to preserve original text.
CREATE TABLE quarantine.bronze_rejects (
    quarantine_id           BIGINT              NOT NULL
                                CONSTRAINT pk_bronze_rejects PRIMARY KEY IDENTITY,
    batch_id                UNIQUEIDENTIFIER    NOT NULL,
    rejection_reason        NVARCHAR(1000)      NOT NULL,
    failed_column           NVARCHAR(100)       NULL,
    quarantined_at          DATETIME2(0)        NOT NULL
                                CONSTRAINT df_bronze_reject_ts DEFAULT SYSUTCDATETIME(),
    -- Source columns preserved as-received
    patient_id              NVARCHAR(500)   NULL,
    birth_year              NVARCHAR(500)   NULL,
    age                     NVARCHAR(500)   NULL,
    sex                     NVARCHAR(500)   NULL,
    race_ethnicity          NVARCHAR(500)   NULL,
    state                   NVARCHAR(500)   NULL,
    encounter_id            NVARCHAR(500)   NULL,
    icd10_code              NVARCHAR(500)   NULL,
    diagnosis_display       NVARCHAR(500)   NULL,
    diagnosis_category      NVARCHAR(500)   NULL,
    severity_index          NVARCHAR(500)   NULL,
    comorbidity_count       NVARCHAR(500)   NULL,
    has_diabetes            NVARCHAR(500)   NULL,
    has_hypertension        NVARCHAR(500)   NULL,
    has_chf                 NVARCHAR(500)   NULL,
    sbp_mmhg                NVARCHAR(500)   NULL,
    dbp_mmhg                NVARCHAR(500)   NULL,
    heart_rate_bpm          NVARCHAR(500)   NULL,
    spo2_pct                NVARCHAR(500)   NULL,
    temperature_f           NVARCHAR(500)   NULL,
    bmi                     NVARCHAR(500)   NULL,
    respiratory_rate        NVARCHAR(500)   NULL,
    hba1c_pct               NVARCHAR(500)   NULL,
    glucose_mg_dl           NVARCHAR(500)   NULL,
    creatinine_mg_dl        NVARCHAR(500)   NULL,
    wbc_10e3_ul             NVARCHAR(500)   NULL,
    nt_probnp_pg_ml         NVARCHAR(500)   NULL,
    medication_adherence_pdc NVARCHAR(500)  NULL,
    readmission_30d_flag    NVARCHAR(500)   NULL,
    triage_timestamp        NVARCHAR(500)   NULL,
    admit_timestamp         NVARCHAR(500)   NULL,
    bed_request_time        NVARCHAR(500)   NULL,
    bed_assign_time         NVARCHAR(500)   NULL,
    unit_assigned           NVARCHAR(500)   NULL,
    bed_occupancy_pct       NVARCHAR(500)   NULL,
    cpt_code                NVARCHAR(500)   NULL,
    procedure_display       NVARCHAR(500)   NULL,
    or_start                NVARCHAR(500)   NULL,
    or_end                  NVARCHAR(500)   NULL,
    actual_or_minutes       NVARCHAR(500)   NULL,
    or_turnover_minutes     NVARCHAR(500)   NULL,
    los_days                NVARCHAR(500)   NULL,
    discharge_timestamp     NVARCHAR(500)   NULL,
    safety_incident_flag    NVARCHAR(500)   NULL,
    incident_type           NVARCHAR(500)   NULL,
    incident_severity       NVARCHAR(500)   NULL,
    claim_id                NVARCHAR(500)   NULL,
    payer                   NVARCHAR(500)   NULL,
    npi_billing             NVARCHAR(500)   NULL,
    drg_weight              NVARCHAR(500)   NULL,
    submitted_charge_usd    NVARCHAR(500)   NULL,
    allowed_amount_usd      NVARCHAR(500)   NULL,
    patient_responsibility_usd NVARCHAR(500) NULL,
    fraud_upcoding_flag     NVARCHAR(500)   NULL,
    fraud_duplicate_flag    NVARCHAR(500)   NULL,
    fraud_unbundling_flag   NVARCHAR(500)   NULL,
    nurse_emp_id            NVARCHAR(500)   NULL,
    nurse_role              NVARCHAR(500)   NULL,
    nurse_unit              NVARCHAR(500)   NULL,
    nurse_tenure_years      NVARCHAR(500)   NULL,
    nurse_fte               NVARCHAR(500)   NULL,
    surgeon_emp_id          NVARCHAR(500)   NULL,
    surgeon_specialty       NVARCHAR(500)   NULL,
    shift_hours             NVARCHAR(500)   NULL,
    patients_per_nurse_ratio NVARCHAR(500)  NULL,
    overtime_hours          NVARCHAR(500)   NULL,
    burnout_exhaustion_mbi  NVARCHAR(500)   NULL,
    burnout_cynicism_mbi    NVARCHAR(500)   NULL,
    turnover_risk_index     NVARCHAR(500)   NULL,
    cahps_nurse_communication NVARCHAR(500) NULL,
    cahps_doctor_communication NVARCHAR(500) NULL,
    cahps_responsiveness    NVARCHAR(500)   NULL,
    cahps_pain_management   NVARCHAR(500)   NULL,
    cahps_discharge_info    NVARCHAR(500)   NULL,
    cahps_care_transition   NVARCHAR(500)   NULL,
    cahps_cleanliness       NVARCHAR(500)   NULL,
    cahps_quietness         NVARCHAR(500)   NULL,
    surgical_kit_id         NVARCHAR(500)   NULL,
    kit_name                NVARCHAR(500)   NULL,
    kit_unit_cost_usd       NVARCHAR(500)   NULL,
    kit_current_stock       NVARCHAR(500)   NULL,
    kit_reorder_point       NVARCHAR(500)   NULL,
    kit_lead_time_days      NVARCHAR(500)   NULL,
    kit_expiration_date     NVARCHAR(500)   NULL,
    stockout_risk_flag      NVARCHAR(500)   NULL,
    weekly_procedure_volume NVARCHAR(500)   NULL,
    projected_demand_4wk    NVARCHAR(500)   NULL,
    days_of_supply          NVARCHAR(500)   NULL,
    hedis_hba1c_tested      NVARCHAR(500)   NULL,
    hedis_hba1c_poor_control NVARCHAR(500)  NULL,
    pdsa_cycle_id           NVARCHAR(500)   NULL,
    himss_emram_stage       NVARCHAR(500)   NULL
);
GO

CREATE NONCLUSTERED INDEX ix_bronze_rejects_batch
    ON quarantine.bronze_rejects (batch_id, failed_column);
GO


-- ── SILVER FLAGS ──────────────────────────────────────────────────────────────
-- Rows that passed Bronze typing but failed Silver cross-field validation.
-- These rows also remain in silver.encounters_clean with _validation_flag set.
CREATE TABLE quarantine.silver_flags (
    quarantine_id       BIGINT          NOT NULL
                            CONSTRAINT pk_silver_flags PRIMARY KEY IDENTITY,
    batch_id            UNIQUEIDENTIFIER NOT NULL,
    encounter_id        NVARCHAR(50)    NOT NULL,
    flag_reason         NVARCHAR(500)   NOT NULL,
    quarantined_at      DATETIME2(0)    NOT NULL
                            CONSTRAINT df_silver_flag_ts DEFAULT SYSUTCDATETIME()
);
GO

CREATE NONCLUSTERED INDEX ix_silver_flags_batch
    ON quarantine.silver_flags (batch_id, flag_reason);
GO

CREATE NONCLUSTERED INDEX ix_silver_flags_encounter
    ON quarantine.silver_flags (encounter_id);
GO


-- ── CONSOLIDATED QUALITY VIEW ─────────────────────────────────────────────────
CREATE OR ALTER VIEW quarantine.vw_quality_summary AS
SELECT
    batch_id,
    'PYTHON_PRELOAD'        AS quarantine_source,
    reject_reason           AS rejection_reason,
    COUNT(*)                AS row_count,
    MIN(quarantined_at)     AS first_seen_at,
    MAX(quarantined_at)     AS last_seen_at
FROM quarantine.python_preload_rejects
GROUP BY batch_id, reject_reason

UNION ALL

SELECT
    batch_id,
    'BRONZE_REJECT'         AS quarantine_source,
    rejection_reason,
    COUNT(*)                AS row_count,
    MIN(quarantined_at)     AS first_seen_at,
    MAX(quarantined_at)     AS last_seen_at
FROM quarantine.bronze_rejects
GROUP BY batch_id, rejection_reason

UNION ALL

SELECT
    batch_id,
    'SILVER_FLAG'           AS quarantine_source,
    flag_reason             AS rejection_reason,
    COUNT(*)                AS row_count,
    MIN(quarantined_at)     AS first_seen_at,
    MAX(quarantined_at)     AS last_seen_at
FROM quarantine.silver_flags
GROUP BY batch_id, flag_reason;
GO
