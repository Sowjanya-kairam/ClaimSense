"""
Document Intake. Reads the claim pdfs and returns them into clean, typed json.

"""

from pathlib import Path
from app import llm
from llm import parse, pdf_part, text_part

from app.schemas import ClaimForm, SurveyReport, FirReport

COMMON_RULES = """You are a careful data-entry assistant at an Indian motor insurance company.
Read the attached document and fill every field of the schema.
Rules:
- Dates in the document are Indian format DD/MM/YYYY. Return them as YYYY-MM-DD.
- Times may be 12-hour (e.g. 7:45 PM). Return 24-hour HH:MM (e.g. 19:45).
- Amounts like "Rs. 22,500" become the number 22500.
- Copy facts exactly as written. Do NOT correct, guess or fill gaps using common sense.
- If a text field is genuinely absent, return an empty string."""

DOCUMENTS = {
    "claim_form.pdf" : (ClaimForm, "This is a claim form filled by the policyholder. "
                                  "garage_id is the code before the dash (e.g. G07). "
                                  "witness_available is true if the witness line starts with Yes."),
    "survey_report.pdf" : (SurveyReport, "This is an independent surveyor's inspection report. "
                                        "Map the Category column: Metal->metal, Plastic/Rubber->plastic_rubber, "
                                        "Fibre glass->fibre_glass, Glass->glass, Labour->labour. "
                                        "Do not include the total row as an item. "
                                        "cause_consistent_with_claim reflects the surveyor's written opinion."),
    "fir.pdf" : (FirReport, "This is a police First Information Report (FIR). "
                           "breath_alcohol_mg_per_100ml is the numeric breath analyser reading, or null if not tested. "
                           "driver_intoxicated is true only if the FIR records drunken driving.")
}

def extract_documents(docs_dir: Path) -> tuple[dict, list[dict]]:
    """Extracts the documents in the given directory and returns a dict of Pydantic objects and a list of usage info."""
    folder = Path(docs_dir)

    for required in ("claim_form.pdf","survey_report.pdf"):
        if not (folder / required).exists():
            raise FileNotFoundError(f"Required document {required} not found in {docs_dir}")
    extracted = {}
    usage_info = []
    for filename, (schema, extra) in DOCUMENTS.items():
        path = Path(docs_dir) / filename
        key = {"claim_form.pdf": "claim_form", "survey_report.pdf": "survey_report", "fir.pdf": "fir"}[filename]
        if not path.exists():
            extracted[key] = None
            continue
        parsed, usage = llm.parse(
            step=f"intake: {key}",
            instructions =COMMON_RULES + "\n" + extra,
            content = [pdf_part(path)],
            schema = schema
        )
        extracted[key] = parsed.model_dump()
        usage_info.append(usage)
    return extracted, usage_info