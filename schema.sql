-- ============================================================================
-- Claims Triage & Assignment (CTA) Database Schema
-- ============================================================================
-- This file contains the complete DDL for the CTA data domain.
-- Execute these statements in a Databricks SQL notebook or SQL editor.
-- ============================================================================

-- Create Schema
CREATE SCHEMA IF NOT EXISTS shreya_mishra.cta
COMMENT 'Claims Triage & Assignment (CTA) data domain';

USE shreya_mishra.cta;

-- ============================================================================
-- POLICYHOLDER Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS policyholder (
  policyholder_id  STRING       NOT NULL  COMMENT 'PK Unique identifier for each policyholder',
  first_name       VARCHAR(50)            COMMENT 'Policyholder first name (A-Z)',
  last_name        VARCHAR(50)            COMMENT 'Policyholder last name (A-Z)',
  email_address    VARCHAR(100)           COMMENT 'Contact email (user@domain.com)',
  phone_number     VARCHAR(15)            COMMENT 'Contact phone ((999)999-9999)',
  mailing_address  VARCHAR(100)           COMMENT 'Mailing address – letters & numbers',
  CONSTRAINT pk_policyholder PRIMARY KEY (policyholder_id)
)
COMMENT 'Stores policyholder personal and contact information';

-- ============================================================================
-- POLICY Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS policy (
  policy_id         STRING       NOT NULL  COMMENT 'PK  Unique identifier for each policy',
  policyholder_id   STRING       NOT NULL  COMMENT 'FK  References policyholder.policyholder_id',
  policy_number     VARCHAR(30)            COMMENT 'Policy reference number (letters & numbers)',
  policy_type       VARCHAR(50)            COMMENT 'Type of policy: Auto, Home, Property',
  effective_date    DATE                   COMMENT 'Policy start date (MM-DD-YYYY)',
  expiration_date   DATE                   COMMENT 'Policy end date (MM-DD-YYYY)',
  coverage_limit    DECIMAL(12,2)          COMMENT 'Maximum coverage amount ($999,999.99)',
  policy_status     VARCHAR(20)            COMMENT 'Current status: Active, Expired or Cancelled',
  CONSTRAINT pk_policy             PRIMARY KEY (policy_id),
  CONSTRAINT fk_policy_policyholder FOREIGN KEY (policyholder_id)
    REFERENCES policyholder (policyholder_id)
)
COMMENT 'Stores insurance policy details and coverage information';

-- ============================================================================
-- INCOMING_CLAIM Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS incoming_claim (
  claim_id          STRING        NOT NULL  COMMENT 'PK  Unique identifier for each claim',
  claim_number      VARCHAR(30)             COMMENT 'Human-readable claim reference (letters & numbers)',
  policy_id         STRING        NOT NULL  COMMENT 'FK  References policy.policy_id',
  policyholder_id   STRING        NOT NULL  COMMENT 'FK  References policyholder.policyholder_id',
  date_reported     TIMESTAMP               COMMENT 'Date and time claim was reported (MM-DD-YYYY HH:MM)',
  date_of_loss      DATE                    COMMENT 'Date the loss event occurred (MM-DD-YYYY)',
  claim_type        VARCHAR(50)             COMMENT 'Category of claim: Auto, Property, Liability',
  claimed_amount    DECIMAL(12,2)           COMMENT 'Amount claimed by policyholder ($999,999.99)',
  loss_description  VARCHAR(500)            COMMENT 'Free-text description of the loss event',
  claim_status      VARCHAR(25)             COMMENT 'Workflow status: New, Triaged, Assigned, In Review, Closed or Escalated',
  assigned_adjuster_id STRING                COMMENT 'FK  References adjuster.adjuster_id (added for assignment tracking)',
  CONSTRAINT pk_incoming_claim          PRIMARY KEY (claim_id),
  CONSTRAINT fk_claim_policy            FOREIGN KEY (policy_id)
    REFERENCES policy (policy_id),
  CONSTRAINT fk_claim_policyholder      FOREIGN KEY (policyholder_id)
    REFERENCES policyholder (policyholder_id)
)
COMMENT 'Captures all newly submitted insurance claims';

-- ============================================================================
-- CLAIM_TRIAGE Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS claim_triage (
  triage_id           STRING        NOT NULL  COMMENT 'PK  Unique identifier for each triage record',
  claim_id            STRING        NOT NULL  COMMENT 'FK  References incoming_claim.claim_id',
  risk_score          DECIMAL(5,2)            COMMENT 'Calculated risk score (0.00–100.00)',
  severity_level      VARCHAR(20)             COMMENT 'Assessed severity: Low, Medium, High or Critical',
  fraud_indicator     BOOLEAN                 COMMENT 'Whether fraud is suspected (true/false)',
  triage_notes        VARCHAR(500)            COMMENT 'Free-text notes from triage process',
  triage_timestamp    TIMESTAMP               COMMENT 'When triage was performed (MM-DD-YYYY HH:MM)',
  CONSTRAINT pk_claim_triage      PRIMARY KEY (triage_id),
  CONSTRAINT fk_triage_claim      FOREIGN KEY (claim_id)
    REFERENCES incoming_claim (claim_id)
)
COMMENT 'Stores triage results and risk assessments for each claim';

-- ============================================================================
-- ADJUSTER Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS adjuster (
  adjuster_id         STRING       NOT NULL  COMMENT 'PK  Unique identifier for each adjuster',
  adjuster_name       VARCHAR(75)            COMMENT 'Full name of the adjuster (A-Z)',
  department          VARCHAR(50)            COMMENT 'Assigned department (e.g. Claims Department)',
  skill_level         VARCHAR(25)            COMMENT 'Proficiency level: Junior, Senior or Expert',
  workload_capacity   INT                    COMMENT 'Maximum claims adjuster can handle (0-99)',
  active_status       BOOLEAN                COMMENT 'Whether adjuster is active (true/false)',
  CONSTRAINT pk_adjuster PRIMARY KEY (adjuster_id)
)
COMMENT 'Stores adjuster information and capacity';

-- ============================================================================
-- CLAIM_ASSIGNMENT Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS claim_assignment (
  assignment_id       STRING        NOT NULL  COMMENT 'PK  Unique identifier for each assignment record',
  claim_id            STRING        NOT NULL  COMMENT 'FK  References incoming_claim.claim_id',
  adjuster_id         STRING        NOT NULL  COMMENT 'FK  References adjuster.adjuster_id',
  assignment_date     TIMESTAMP               COMMENT 'When assignment was made (MM-DD-YYYY HH:MM)',
  assignment_status   VARCHAR(25)             COMMENT 'Current status: Assigned, In Progress, Completed or Reassigned',
  CONSTRAINT pk_claim_assignment        PRIMARY KEY (assignment_id),
  CONSTRAINT fk_assignment_claim        FOREIGN KEY (claim_id)
    REFERENCES incoming_claim (claim_id),
  CONSTRAINT fk_assignment_adjuster     FOREIGN KEY (adjuster_id)
    REFERENCES adjuster (adjuster_id)
)
COMMENT 'Tracks claim-to-adjuster assignments and workflow status';

-- ============================================================================
-- NOTIFICATION Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS notification (
  notification_id      STRING        NOT NULL  COMMENT 'PK  Unique identifier for each notification',
  claim_id             STRING        NOT NULL  COMMENT 'FK  References incoming_claim.claim_id',
  recipient            VARCHAR(100)            COMMENT 'Target recipient (email or user ID)',
  notification_type    VARCHAR(50)             COMMENT 'Type: Email, SMS or In-App Alert',
  message_content      VARCHAR(500)            COMMENT 'Notification message body',
  sent_timestamp       TIMESTAMP               COMMENT 'When notification was sent (MM-DD-YYYY HH:MM)',
  delivery_status      VARCHAR(25)             COMMENT 'Delivery status: Sent, Delivered, Failed or Pending',
  CONSTRAINT pk_notification        PRIMARY KEY (notification_id),
  CONSTRAINT fk_notification_claim  FOREIGN KEY (claim_id)
    REFERENCES incoming_claim (claim_id)
)
COMMENT 'Logs all notifications sent to policyholders and adjusters';

-- ============================================================================
-- REPORTING_METRICS Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS reporting_metrics (
  metric_id                STRING        NOT NULL  COMMENT 'PK  Unique identifier for each metrics snapshot',
  metric_date              DATE                    COMMENT 'Reporting date (MM-DD-YYYY)',
  claims_received          BIGINT                  COMMENT 'Total claims received on metric_date (0-99999999)',
  claims_triaged           BIGINT                  COMMENT 'Total claims triaged on metric_date (0-99999999)',
  claims_assigned          BIGINT                  COMMENT 'Total claims assigned on metric_date (0-99999999)',
  average_risk_score       DECIMAL(5,2)            COMMENT 'Mean risk score across all triaged claims (0.00-100.00)',
  average_assignment_time  DECIMAL(10,2)           COMMENT 'Mean time (decimal hours/minutes) to assign a claim',
  CONSTRAINT pk_reporting_metrics PRIMARY KEY (metric_id)
)
COMMENT 'Daily aggregate metrics snapshot for CTA pipeline reporting';

-- ============================================================================
-- Post-Creation: Add assigned_adjuster_id to incoming_claim if needed
-- ============================================================================
-- If the table was created before this field was added, uncomment and run:
-- ALTER TABLE incoming_claim ADD COLUMN assigned_adjuster_id STRING COMMENT 'FK References adjuster.adjuster_id';