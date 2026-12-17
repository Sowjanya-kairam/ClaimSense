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

INCONSISTENCY_POINTS = {"high":25, "medium":10, "low":0}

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


def assess_amount(items:list[dict],policy:dict, loss_date_str:str)->dict:
    """
    Surveyor assesssment item lines [{'description','category','amount'}]
    Return full breakdown
    """
    loss_date = to_date(loss_date_str)
    vechicle_age_in_months = months_between(to_date(policy['registration_date']), loss_date)
    zero_dep = policy['zero_dep']
    lines =[]

    for item in items:
        if zero_dep:
            rate = 0.0
        elif item['category'] == 'metal':
            rate = metal_deprication_rate(veh_age_in_months=vechicle_age_in_months)
        else :
            rate =CATEGORY_DEPRECATION.get(item['category'])
        deprecation = round(item['amount']*rate, 2)
        lines.append({**item, 
                     "deprecation_rate" : rate, 
                     "deprecation": deprecation,
                     "net" : item['amount'] - deprecation
                       })
    gross = sum(line['amount'] for line in lines)
    total_deprecation = sum(line['deprecation'] for line in lines)

    deductible = 2000 if policy['engine_cc']>1500 else 1000

    idv = float(policy['idv'])
    #Repair cost above 75% of IDV -> constructive total loss, settled on IDV basis.

    total_loss = gross>config.TOTAL_LOSS_RATIO*idv
    if total_loss:
        payable = idv-deductible
    else:
        payable = min(max(gross-total_deprecation-deductible,0),idv)

    return {
        "vehicle_age_months": vechicle_age_in_months,
        "zero_dep" : zero_dep,
        "lines": lines,
        "gross_assessed":gross,
        "total_depreciation": total_deprecation,
        "deductible": deductible,
        "idv":idv,
        "total_loss":total_loss,
        "payable":payable
    }

#----------------------------------------
#Fraud Score
#----------------------------------------
def fraud_score(policy:dict | None,
                form:dict, 
                survey: dict,
                fir: dict |None,
                prior_claims_12m :int,
                garage:dict|None,
                inconsistencies:list[dict]                
                )->dict:
    """
    Adds up points for every red flag.
    returns {'score','signals'} where signal explain score
    """
    signals = []

    def flag(code:str, detail:str, points:int|None):
        signals.append({"Code":code,
                        "points":points if points else FRAUD_POINTS[code],
                        "detail" :detail
                        })

    loss_date = to_date(form['loss_date'])

    if policy:
        days_since_start = (loss_date - to_date(policy['start_date'])).days
        if 0<=days_since_start<=config.EARLY_CLAIM_DAYS:
            flag('EARLY_CLAIM', f"Accident {days_since_start} days after policy start")

    if garage and garage['watchlist']:
        flag('WATCHLIST_GARAGE',  f"Garage {garage['garage_id']} ({garage['name']}) is on the fraud watchlist")
    if fir and fir['incident_date'] != form['loss_date']:
        flag('FIR_DATE_MISMATCH', f"FIR says {fir['incident_date']}, claim form says {form['loss_date']}")

    if prior_claims_12m>=2:
        flag("REPEAT_CLAIMANT", f"{prior_claims_12m} claims on this policy in the last 12 months")

    
    delay = (to_date(form["intimation_date"]) - loss_date).days
    if delay > config.INTIMATION_DAYS_LIMIT:
        flag("LATE_INTIMATION", f"Reported {delay} days after the accident (limit {config.INTIMATION_DAYS_LIMIT})")
    
    surveyor_total = sum(item["amount"] for item in survey["items"])
    if surveyor_total > 0 and form["garage_estimate"] > config.ESTIMATE_INFLATION_RATIO * surveyor_total:
        ratio = form["garage_estimate"] / surveyor_total
        flag("ESTIMATE_INFLATED", f"Garage estimate Rs.{form['garage_estimate']:,.0f} is "
                                  f"{ratio:.0%} of surveyor's Rs.{surveyor_total:,.0f}")

    hour = int(form["loss_time"].split(":")[0])
    if (hour >= 22 or hour < 5) and not form["fir_filled"] and not form["witness_available"]:
        flag("UNWITNESSED_NIGHT_ACCIDENT", f"Accident at {form['loss_time']} with no FIR and no witness")

    for item in inconsistencies:
        points = INCONSISTENCY_POINTS[item["severity"]]
        if points:
            flag("DOCUMENT_INCONSISTENCY",
                 f"{item['topic']}: claim form says '{item['claim_form_says']}', "
                 f"other document says '{item['other_document_says']}'", points)

    return {"score": min(sum(s["points"] for s in signals), 100), "signals": signals}

#----------------------------------------------
# Who handles the claim next
#----------------------------------------------

def decide_route(
        policy_issues:list[dict],
        coverage: dict | None,
        assessment: dict | None, 
        fraud: dict) ->dict:
    """
    Returns {"route", "recommendation", "reasons"}.
      route          : AUTO_APPROVE | ADJUSTER_REVIEW | SIU_INVESTIGATION
      recommendation : APPROVE | REJECT  (the AI's suggestion; a human makes the final call
                       on anything that is not auto-approved)
    Design choice: the AI may auto-APPROVE small clean claims, but it never auto-REJECTS.
    A rejection hurts a customer, so a human always signs it off.
    """
    reasons = []
        
    if policy_issues:
        recommendation = "REJECT"
        reasons += [f"{i['code']}: {i['detail']}" for i in policy_issues]
    elif coverage and not coverage["covered"]:
        recommendation = "REJECT"
        reasons.append(f"Excluded by {', '.join(coverage['exclusion_clause_ids'])}: {coverage['reasoning']}")
    else:
        recommendation = "APPROVE"

    if fraud["score"] >= config.FRAUD_SIU_THRESHOLD:
        route = "SIU_INVESTIGATION"
        reasons.append(f"Fraud score {fraud['score']} >= {config.FRAUD_SIU_THRESHOLD}")
    elif recommendation == "REJECT":
        route = "ADJUSTER_REVIEW"
        reasons.append("Rejections always need human sign-off")
    elif fraud["score"] >= config.FRAUD_REVIEW_THRESHOLD:
        route = "ADJUSTER_REVIEW"
        reasons.append(f"Fraud score {fraud['score']} needs a second look")
    elif assessment and assessment["total_loss"]:
        route = "ADJUSTER_REVIEW"
        reasons.append("Constructive total loss (repair cost > 75% of IDV)")
    elif assessment and assessment["payable"] > config.AUTO_APPROVAL_LIMIT_INR :
        route = "ADJUSTER_REVIEW"
        reasons.append(f"Payable Rs.{assessment['payable']:,} is above the auto-approve limit "
                       f"Rs.{config.AUTO_APPROVAL_LIMIT_INR:,}")
    elif coverage and coverage["confidence"] != "high":
        route = "ADJUSTER_REVIEW"
        reasons.append(f"Coverage decision confidence is {coverage['confidence']}")
    else:
        route = "AUTO_APPROVE"
        reasons.append("Covered, low fraud risk, amount within auto-approve limit")

    return {"route": route, "recommendation": recommendation, "reasons": reasons}
