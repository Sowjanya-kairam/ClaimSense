"""
ClaimSense — Agentic Motor Insurance Claims Processor
Purpose: All SQLite access in one file (policies, prior claims, garages, claims, audit log).
"""

import json
import sqlite3
from datetime import datetime

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (
    policy_number     TEXT PRIMARY KEY,
    holder_name       TEXT,
    phone             TEXT,
    vehicle_reg       TEXT,
    make_model        TEXT,
    engine_cc         INTEGER,
    registration_date TEXT,      -- first registration, used for metal depreciation
    policy_type       TEXT,      -- COMPREHENSIVE or THIRD_PARTY
    start_date        TEXT,
    end_date          TEXT,
    idv               REAL,      -- Insured Declared Value (max the insurer will pay)
    zero_dep          INTEGER    -- 1 if Zero Depreciation add-on was bought
);
CREATE TABLE IF NOT EXISTS prior_claims (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_number TEXT,
    claim_date    TEXT,
    amount        REAL
);
CREATE TABLE IF NOT EXISTS garages (
    garage_id TEXT PRIMARY KEY,
    name      TEXT,
    city      TEXT,
    watchlist INTEGER            -- 1 = flagged by the fraud team
);
CREATE TABLE IF NOT EXISTS claims (
    claim_id        TEXT PRIMARY KEY,
    policy_number   TEXT,
    docs_dir        TEXT,
    thread_id       TEXT,        -- LangGraph thread, used to resume after human review
    status          TEXT,        -- PROCESSING, PENDING_ADJUSTER, PENDING_SIU, APPROVED, REJECTED, FAILED
    route           TEXT,
    recommendation  TEXT,
    fraud_score     INTEGER,
    payable_amount  REAL,
    final_decision  TEXT,
    final_amount    REAL,
    reviewer        TEXT,
    details_json    TEXT,        -- snapshot of extraction, coverage, assessment, fraud for the UI
    letter          TEXT,
    error           TEXT,
    created_at      TEXT,
    updated_at      TEXT
);
CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id  TEXT,
    ts        TEXT,
    step      TEXT,
    actor     TEXT,              -- 'agent' or the reviewer's name
    details   TEXT
);
"""


def now()-> str:
    """Return the current UTC timestamp as a string."""
    return datetime.now().isoformat(timespec="seconds")

def connect()->sqlite3.Connection:
    """Connect to the SQLite database """
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row  # Enable accessing columns by name
    return conn

def init_db()->None:
    """Initialize the database with the required schema."""
    with connect() as conn:
        conn.executescript(SCHEMA)

#------------------------------
# Reference data read only access for Agent 
#-----------------------------
def get_policy(policy_number:str)->dict:
    """Fetch a policy by its policy number."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM policies WHERE policy_number = ?", (policy_number.strip(),)).fetchone()
        return dict(row) if row else None

def count_per_claims(policy_number:str, before_date:str, months:int=12)->int:
    """Count the number of prior claims for a policy within a specified time frame."""
    with connect() as conn:
        row = conn.execute("SELECT COUNT(1) FROM prior_claims WHERE" 
                            "policy_number = ? AND claim_date < ? AND claim_date >= date(?,?)"
                            , (policy_number.strip(), before_date, before_date, f"-{months} months")).fetchone()
    return row[0] if row else 0

def get_garage(garage_id:str)->dict|None:
    """Fetch a garage by its ID."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM garages WHERE garage_id = ?", (garage_id.strip(),)).fetchone()
        return dict(row) if row else None

def save_claim(claim_id: str, **fields) -> None:
    """Save or update a claim in the database."""
    with connect() as conn:
        # Check if the claim already exists
        existing = conn.execute("SELECT 1 FROM claims WHERE claim_id = ?", (claim_id,)).fetchone()
        if existing:
            # Update existing claim
            set_clause = ", ".join(f"{k} = ?" for k in fields.keys())
            values = list(fields.values()) + [claim_id]
            conn.execute(f"UPDATE claims SET {set_clause}, updated_at = ? WHERE claim_id = ?", (*values, now(), claim_id))
        else:
            # Insert new claim
            columns = ", ".join(fields.keys())
            placeholders = ", ".join("?" for _ in fields)
            values = list(fields.values())
            conn.execute(f"INSERT INTO claims (claim_id, {columns}, created_at) VALUES (?, {placeholders}, ?)", (claim_id, *values, now()))

def get_claim(claim_id: str) -> dict | None:
    """Fetch a claim by its claim ID."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id.strip(),)).fetchone()
        if not row:
            return None
        claim_data = dict(row) 
        claim_data['details'] = json.loads(claim_data.pop('details_json') or {})
        return claim_data

def list_claims(status: str | None = None) -> list[dict]:
    """List claims, optionally filtered by status."""

    query = "SELECT claim_id,policy_number, status, route, recommendation, fraud_score, payable_amount," \
    "final_decision, updated_at FROM claims"
    params = tuple()

    if status:
        query += " WHERE status = ?"
        params = (status.strip(),)
    with connect() as conn:
        rows = conn.execute(query + " ORDER BY updated_at DESC", params).fetchall()
    return [dict(row) for row in rows]

def reset_claim(claim_id: str) -> None:
    """Reset a claim's status and related fields."""
    with connect() as conn:
        conn.execute("DELETE FROM audit_log WHERE claim_id = ?", (claim_id.strip(),))
        conn.execute("DELETE FROM claims WHERE claim_id = ?", (claim_id.strip(),))

#------------------------------
# Audit Trail
#------------------------------
def add_audit(claim_id: str, step:str, actor:str, details: dict)->None:
    with connect() as conn:
        conn.execute("INSERT INTO audit_log(claim_id,ts,step, actor,details) VALUES (?,?,?,?,?)"
                     ,(claim_id, now(), step, actor, json.dumps(details, default=json)))

def get_audit(claim_id: str) -> list[dict]:
    """Fetch the audit trail for a claim in chronological order."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, claim_id, ts, step, actor, details FROM audit_log "
            "WHERE claim_id = ? ORDER BY id",
            (claim_id.strip(),),
        ).fetchall()
    entries = [dict(row) for row in rows]
    for entry in entries:
        entry["details"] = json.loads(entry["details"] or "{}")
    return entries()