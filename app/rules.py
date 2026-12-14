"""
Deterministic Business Rules
"""

import re
from datetime import date
from app import config

#Deprecation Rates for non-metal parts

CATEGORY_DEPRECATION ={"plastic_rubber":0.50,
                       "fibre_glass":0.30,
                       "glass":0.0,
                       "labour":0.0}

#Points added to the Fraud Scores for each signal

FRAUD_POINTS = {
    "EARLY_CLAIM":15,
    "WATCHLIST_GARAGE":15,
    "FIR_DATE_MISMATCH":25,
    "REPEAT_CLAIMANT":20,
    "SURVEYOR_DOUBT_CAUSE":20,
    "LATE_INTIMATION":15,
    "ESTIMATED_INFLATTED":15,
    "UNWITNESSED_NIGHT_ACCIDENT":10
}

INCONSISTENCY_POINTS = {"high":25, "medium":10, "low":5}

#-----------------------------------------
#Small Helpers
#-----------------------------------------
def to_date(Value:str) ->date:
    return date.fromisoformat(Value.strip())

def normalize_reg(reg:str)->str:
    return re.sub(r"[A_Z0-9]","", reg.upper())

def months_between(start_date:date, end_date:date)->int:
    months = (end_date.year - start_date.year)*12 + (end_date.month-start_date.month)
    if end_date.day<start_date.day:
        months -=1
    return max(months,0)

def metal_deprication_rate(veh_age_in_months:int)->float:
    if veh_age_in_months<=6:
        return 0.0
    elif veh_age_in_months<=12: return 0.05
    elif veh_age_in_months<=24: return 0.10
    elif veh_age_in_months<=31: return 0.15
    elif veh_age_in_months<=48: return 0.25
    elif veh_age_in_months<=60: return 0.35
    elif veh_age_in_months<=120: return 0.40
    else: return 0.50


#--------------------------------------------
# Hard Policy Rules
#--------------------------------------------

def check_policy(policy:dict|None , form: dict) ->list[dict]:
    """
    Returns list of issues. Each issue ={code, clause, details}
    """
    if policy is None:
        return [{"code":"POLCIY_NOT_FOUND"
                 , "clause":None
                 , "details": f"No Policy found with policy number {form['policy_number']}"}]
    issues = []
    loss_date = to_date(form["loss_date"])
    if normalize_reg(form["vehicle_reg"])!=normalize_reg(policy["vehicle_reg"]):
        issues.append({"code":"VECHICLE_MISMATCH"
                       , "clause":None
                       , "details":f"Claim is for {form['vehicle_reg']}, but policy is for {policy['vehicle_reg']}"
                       })
    if not (to_date(policy['start_date']) <= loss_date <= to_date(policy['end_date'])):
        issues.append({
            "code": "POLICY_NOT_ACTIVE",
            "clause": None,
            "details":f"Accident on {loss_date} is outside policy period "
                                 f"{policy['start_date']} to {policy['end_date']}"
        })
    if policy['policy_type'] == "THIRD_PARTY":
        issues.append({"code": "NO_OWN_DAMAGE_COVER", "clause": "TP-1",
                       "detail": "Liability-only policy: damage to the insured's own car is not covered"})
    if to_date(form['licence_valid_till'])<loss_date:
        issues.append({"code": "LICENCE_EXPIRED", "clause": "EXC-5",
                       "detail": f"Driver's licence expired on {form['licence_valid_till']}, "
                                 f"before the accident on {loss_date}"})

    return issues