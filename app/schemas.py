"""
ClaimSense: Pydantic schemas for the ClaimSense app.

"""
from typing import Literal

from pydantic import BaseModel, Field

#--------------------------------------------------------------
# 1. Document extraction schema
#--------------------------------------------------------------
class ClaimForm(BaseModel):
    """Fields read from the claim form the user submits."""
    policy_number: str = Field(description="The policy number of the insurance claim.")
    claimant_name: str = Field(description="The name of the claimant.")
    vehicle_reg: str = Field(description="The vehicle registration number exactly as written, e.g., TG-01-AB-1234.")
    loss_date: str = Field(description="The date of the accident in YYYY-MM-DD format.")
    loss_time: str = Field(description="The time of the accident in 24h HH:MM format.")
    loss_location: str = Field(description="The location of the accident.")
    information_date: str = Field(description="The date when the information was provided in YYYY-MM-DD format.")   
    driver_name: str = Field(description="The name of the driver at the time of accident.")
    driver_license_no: str = Field(description="The driver's license number.")
    license_valid_till: str = Field(description="The date until which the driver's license is valid in YYYY-MM-DD format.")
    vehicle_use_at_time: str = Field(description="The purpose for which the vehicle was being used at the time of the accident in claimant's statement.")
    accident_description: str = Field(description="The description of the accident as provided by the claimant.")   
    damaged_areas:list[str] = Field(description="The list of damaged areas of the vehicle as provided by the claimant.")    
    fir_filled:bool = Field(description="Whether the First Information Report (FIR) has been filed or not.")    
    witness_available:bool = Field(description="Whether any witness is available or not.")
    garage_id: str = Field(description="The ID of the garage where the vehicle is taken for repair.")
    garage_estimate: float = Field(description="The estimated cost of repair provided by the garage.")  

class AssessedItem(BaseModel):
    """One line of the surveyor's assessment table."""
    description: str = Field(description="Description of the damaged part or area.")
    category: Literal["metal", "plastic_rubber", "fibre_glass", "glass", "labour"] = Field(description="The category of the damaged part or area.")
    amount: float = Field(description="Assessed amount in rupees before depreciation")

class SurveyReport(BaseModel):
    """The surveyor's assessment report."""
    surveyor_name: str = Field(description="The name of the surveyor.")
    inspection_date: str = Field(description="The date of inspection in YYYY-MM-DD format.")
    damaged_areas: list[str] = Field(description="The list of damaged areas of the vehicle as observed by the surveyor.")
    observations: str = Field(description="The surveyor's observations about the accident and damages.")    
    cause_consistent_with_claim:str = Field(description="Surveyor's own opinion as written in the report")
    items:list[AssessedItem] = Field(description="The list of assessed items with their descriptions, categories, and amounts.")

class FirReport(BaseModel):
    """The First Information Report (FIR) details."""
    fir_number: str = Field(description="The FIR number.")
    incident_date: str = Field(description="The date of the FIR in YYYY-MM-DD format.")
    incident_time: str = Field(description="The time of the FIR in 24h HH:MM format.")
    location: str = Field(description="The location of the incident as mentioned in the FIR.")
    summary: str = Field(description="A brief summary of the FIR.")
    driver_intoxicated: bool = Field(description="Whether the driver was intoxicated as per the FIR.")  
    breath_alcohol_mg_per_100ml: float | None = Field(description="The breath alcohol level in mg per litre as per the FIR if recorded, else None.")

#---------------------------------------------------------------
# 2. Coverage decision (RAG over policy wording)
#---------------------------------------------------------------
class CoverageDecision(BaseModel):
    """The coverage decision based on the policy wording."""
    covered: bool = Field(description="Whether the claim is covered by the policy or not.")
    exclusion_clause_ids: list[str] = Field(description="List of exclusion clause IDs that apply to this claim, if any.")
    reasoning: str = Field(description="The reasoning behind the coverage decision, referencing the policy wording and relevant clauses.")  
    confidence: Literal["high", "medium", "low"] = Field(description="The confidence level of the coverage decision based on the analysis of the policy wording and claim details.")    


# ---------------------------------------------------------------------------
# 3. Cross-document consistency (fraud signal)
# ---------------------------------------------------------------------------
class Inconsistency(BaseModel):
    """Base model for inconsistencies found across documents."""
    topic: str = Field(description="The topic or aspect of the claim where inconsistency is found.")    
    claim_form_says: str = Field(description="What the claim form states regarding this topic.")
    other_document_say: str = Field(description="What other documents (e.g., survey report, FIR) state regarding this topic.")
    severity: Literal["high", "medium", "low"] = Field(description="The severity of the inconsistency in terms of potential fraud risk.")   


class ConsistencyReport(BaseModel):
    """The report of inconsistencies found across documents."""
    inconsistencies: list[Inconsistency] = Field(description="A list of inconsistencies found across the claim form, survey report, and FIR.")


# ---------------------------------------------------------------------------
# 4. Human review input (adjuster / SIU decision sent to the API)
# ---------------------------------------------------------------------------
class ReviewDecision(BaseModel):
    """The human review decision on the claim."""
    decision: Literal["APPROVE", "REJECT"] = Field(description="The decision made by the human reviewer regarding the claim.")
    reviewer: str = Field(description="The name or ID of the human reviewer making the decision.")
    approved_amount: float  = Field(description="The approved amount for the claim if the decision is APPROVE, else 0.")
    notes: str = Field(description= "Shown to the customer in the decision letter. "
                                                "Required when the reviewer overrides the AI recommendation.")