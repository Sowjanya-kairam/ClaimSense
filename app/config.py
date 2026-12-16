"""
ClaimSense — Agentic Motor Insurance Claims Processor
Purpose: One place for every setting: models, prices, file paths and business thresholds.
         Business rules (limits, thresholds) live here so a claims manager can change them
         without touching agent code.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # Load environment variables from .env file

#--------------------------------------------------------------
# model Names
#--------------------------------------------------------------
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")  # Default to gpt-4.1-mini if not set
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")  # Default to text-embedding-3-small if not set

#price per 1 million tokens in USD:(input, output, cached input) for each model. These are used to calculate the cost of processing each claim.
# PRICES_USD_PER_1M = {
#     "gpt-4.1-mini":           (0.40, 1.60, 0.10),
#     "gpt-4o-mini":            (0.15, 0.60, 0.075),
#     "gpt-4.1":                (2.00, 8.00, 0.50),
#     "gpt-4o":                 (2.50, 10.00, 1.25),
#     "text-embedding-3-small": (0.02, 0.00, 0.00),
# }

PRICES_USD_PER_1M = {
    "gpt-4.1-mini":           (0.40, 1.60),
    "gpt-4o-mini":            (0.15, 0.60),
    "gpt-4.1":                (2.00, 8.00),
    "gpt-4o":                 (2.50, 10.00),
    "text-embedding-3-small": (0.02, 0.00),
}

USD_TO_INR = float(os.getenv("USD_TO_INR", 92))  # Default to 92 if not set

#--------------------------------------------------------------
# file paths    
#--------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent  # Root directory of the project
DATA_DIR = ROOT_DIR / "data"  # Directory for data files
DB_PATH = DATA_DIR / "claims.db"  # Path to the SQLite database file
CHECKPOINT_DB_PATH = DATA_DIR / "checkpoints.db"  # Path to the checkpoint database file
SAMPLE_CLAIMS_DIR = DATA_DIR / "sample_claims"  # Directory for sample claims
UPLOADS_DIR = DATA_DIR / "uploads"  # Directory for uploaded files
POLICY_WORDING_PATH = DATA_DIR / "policy_wording.md"  # Path to the policy wording text file
POLICY_INDEX_PATH = DATA_DIR / "policy_index.json"  # Path to the policy index JSON file
EVAL_LABELS_PATH = DATA_DIR / "eval_labels.json"  # Path to the evaluation labels JSON file


#--------------------------------------------------------------
# business thresholds
#--------------------------------------------------------------
# Thresholds for decision-making in the claims process
AUTO_APPROVAL_LIMIT_INR = 50000  # Claims below this amount can be auto-approved. above this, a human must approve even a clean claim
FRAUD_SIU_THRESHOLD = 50  # Inconsistency severity above this threshold triggers a referral to the Special Investigation Unit (SIU)
FRAUD_REVIEW_THRESHOLD = 30  # Inconsistency severity above this threshold triggers a adjuster review 
TOTAL_LOSS_RATIO = 0.75 # If the assessed damage exceeds this ratio of the vehicle's value, it may be considered a total loss
INTIMATION_DAYS_LIMIT = 7  # Claims must be intimated within this many days of the incident to be considered valid
EARLY_CLAIM_DAYS = 30  # Claims filed within this many days of the incident are considered early claims
ESTIMATE_INFLATION_RATIO = 1.40  # If the surveyor's estimate exceeds this ratio of the policy's sum insured, it may trigger further review

#--------------------------------------------------------------
#RAG Top k: The number of top RAG (Red, Amber, Green) items to consider in the coverage decision
#--------------------------------------------------------------
RETRIEVAL_TOP_K = 6  # Number of top RAG items to consider in the coverage decision
