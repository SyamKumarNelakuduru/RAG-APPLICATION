from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import re

from routers.search import search_chunks, SearchRequest
from services.query_service import (
    get_patient_by_number,
    get_patients_by_numbers,
    get_patients_by_condition,
    get_patients_by_drug,
    count_patients_by_condition,
    count_patients_by_drug,
    list_all_drugs,
    list_all_conditions,
    get_summary_stats,
    get_least_used_drug,
    get_most_used_drug,
    get_most_common_condition,
    get_least_common_condition,
)

router = APIRouter()


class AskRequest(BaseModel):
    question: str | None = None
    query: str | None = None
    top_k: int = 3


KNOWN_CONDITIONS = [
    "Hypertension",
    "Type 2 Diabetes",
    "Thyroid Disorder",
    "Pain Management",
    "High Cholesterol",
    "Asthma",
    "Infection",
    "Depression",
]

KNOWN_DRUGS = [
    "Sertraline",
    "Gabapentin",
    "Naproxen",
    "Albuterol",
    "Losartan",
    "Metformin",
    "Tramadol",
    "Azithromycin",
    "Ranitidine",
    "Acetaminophen",
    "Escitalopram",
    "Simvastatin",
    "Warfarin",
    "Omeprazole",
    "Lisinopril",
    "Ciprofloxacin",
    "Levothyroxine",
    "Ibuprofen",
    "Prednisone",
    "Fluoxetine",
    "Amlodipine",
    "Atorvastatin",
    "Pantoprazole",
    "Insulin Glargine",
]


def detect_patient_numbers(question: str):
    matches = re.findall(r"\bpatient\s+(\d+)\b", question, re.IGNORECASE)
    return [int(num) for num in matches]


def detect_known_condition(question: str):
    for condition in KNOWN_CONDITIONS:
        if condition.lower() in question.lower():
            return condition
    return None


def detect_known_drug(question: str):
    for drug in KNOWN_DRUGS:
        if drug.lower() in question.lower():
            return drug
    return None


def is_condition_question(question: str):
    q = question.lower()
    return "condition" in q or "patients have" in q


def is_drug_question(question: str):
    q = question.lower()
    return "drug" in q or "drugs" in q or "taking" in q or "using" in q


def is_count_question(question: str):
    q = question.lower()
    return "how many" in q or "count" in q or "number of" in q


def is_list_question(question: str):
    q = question.lower()
    return (
        "list" in q
        or "show all" in q
        or "which patients" in q
        or "who is" in q
        or "who are" in q
    )


def is_summary_question(question: str):
    q = question.lower()
    return (
        "summarize" in q
        or "summary" in q
        or "overview" in q
        or "about this document" in q
        or "what is this file about" in q
    )


def is_least_used_drug_question(question: str):
    q = question.lower()
    return (
        "least used drug" in q
        or "less used drug" in q
        or "least common drug" in q
    )


def is_most_used_drug_question(question: str):
    q = question.lower()
    return "most used drug" in q or "most common drug" in q


def is_most_common_condition_question(question: str):
    q = question.lower()
    return "most common condition" in q or "most used condition" in q


def is_least_common_condition_question(question: str):
    q = question.lower()
    return "least common condition" in q or "less common condition" in q


@router.post("/ask")
def ask_question(body: AskRequest):
    question = (body.question or body.query or "").strip()

    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    print("STEP 1: entered /ask")

    patient_numbers = detect_patient_numbers(question)
    condition = detect_known_condition(question)
    drug = detect_known_drug(question)

    print(f"[DEBUG] patient_numbers: {patient_numbers}")
    print(f"[DEBUG] condition: {condition}")
    print(f"[DEBUG] drug: {drug}")

    # 1. Analytics / aggregation questions
    if is_least_used_drug_question(question):
        result = get_least_used_drug()
        if not result:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}
        return {
            "answer": f"The least used drug is {result['drug']}, used by {result['usage_count']} patient(s).",
            "matches": []
        }

    if is_most_used_drug_question(question):
        result = get_most_used_drug()
        if not result:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}
        return {
            "answer": f"The most used drug is {result['drug']}, used by {result['usage_count']} patient(s).",
            "matches": []
        }

    if is_most_common_condition_question(question):
        result = get_most_common_condition()
        if not result:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}
        return {
            "answer": f"The most common condition is {result['condition']}, found in {result['condition_count']} patient(s).",
            "matches": []
        }

    if is_least_common_condition_question(question):
        result = get_least_common_condition()
        if not result:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}
        return {
            "answer": f"The least common condition is {result['condition']}, found in {result['condition_count']} patient(s).",
            "matches": []
        }

    # 2. Summary questions
    if is_summary_question(question):
        stats = get_summary_stats()
        if not stats["total_patients"]:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}

        conditions_text = ", ".join(stats["conditions"][:8]) if stats["conditions"] else "none"
        drugs_text = ", ".join(stats["drugs"][:8]) if stats["drugs"] else "none"

        answer = (
            f"This document contains {stats['total_patients']} patient records. "
            f"Conditions include {conditions_text}. "
            f"Drugs include {drugs_text}."
        )
        return {"answer": answer, "matches": []}

    # 3. Exact patient lookup
    if len(patient_numbers) == 1:
        record = get_patient_by_number(patient_numbers[0])

        if not record:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}

        patient_num = record["patient_number"]

        if is_condition_question(question):
            answer = f"Patient {patient_num} has {record['condition']}."
        elif is_drug_question(question):
            answer = f"Patient {patient_num} is using {record['drug']}."
        else:
            answer = (
                f"Patient {patient_num} has {record['condition']} "
                f"and is using {record['drug']}."
            )

        return {"answer": answer, "matches": [record]}

    # 4. Multi-patient comparison
    if len(patient_numbers) >= 2:
        records = get_patients_by_numbers(patient_numbers)

        if not records:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}

        patient_to_record = {record["patient_number"]: record for record in records}

        parts = []
        for pnum in patient_numbers:
            record = patient_to_record.get(pnum)
            if not record:
                continue

            if is_condition_question(question):
                parts.append(f"Patient {pnum} has {record['condition']}")
            elif is_drug_question(question):
                parts.append(f"Patient {pnum} is using {record['drug']}")
            else:
                parts.append(
                    f"Patient {pnum} has {record['condition']} "
                    f"and is using {record['drug']}"
                )

        if not parts:
            return {"answer": "I could not find the answer in the provided documents.", "matches": records}

        answer = ", and ".join(parts) + "."
        return {"answer": answer, "matches": records}

    # 5. Count questions by condition or drug
    if is_count_question(question):
        if condition:
            total = count_patients_by_condition(condition)
            return {
                "answer": f"There are {total} patients with {condition}.",
                "matches": []
            }

        if drug:
            total = count_patients_by_drug(drug)
            return {
                "answer": f"There are {total} patients taking {drug}.",
                "matches": []
            }

    # 6. Condition-based questions
    if condition:
        records = get_patients_by_condition(condition)

        if not records:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}

        patient_list = [f"Patient {r['patient_number']}" for r in records]

        if is_count_question(question):
            answer = f"There are {len(records)} patients with {condition}."
        elif is_list_question(question) or "patients have" in question.lower():
            answer = f"The patients with {condition} are {', '.join(patient_list)}."
        elif is_drug_question(question):
            drug_list = sorted(set(r["drug"] for r in records if r.get("drug")))
            answer = f"The drugs used for {condition} are {', '.join(drug_list)}."
        else:
            answer = f"I found {len(records)} patients with {condition}."

        return {"answer": answer, "matches": records}

    # 7. Drug-based questions
    if drug:
        records = get_patients_by_drug(drug)

        if not records:
            return {"answer": "I could not find the answer in the provided documents.", "matches": []}

        patient_list = [f"Patient {r['patient_number']}" for r in records]

        if is_count_question(question):
            answer = f"There are {len(records)} patients taking {drug}."
        elif is_list_question(question) or "who is" in question.lower() or "who are" in question.lower():
            answer = f"The patients taking {drug} are {', '.join(patient_list)}."
        else:
            answer = f"I found {len(records)} patients taking {drug}."

        return {"answer": answer, "matches": records}

    # 8. Generic list questions
    if is_list_question(question):
        if "all drugs" in question.lower():
            drugs = list_all_drugs()
            if not drugs:
                return {"answer": "I could not find the answer in the provided documents.", "matches": []}
            return {"answer": f"The drugs are {', '.join(drugs)}.", "matches": []}

        if "all conditions" in question.lower():
            conditions = list_all_conditions()
            if not conditions:
                return {"answer": "I could not find the answer in the provided documents.", "matches": []}
            return {"answer": f"The conditions are {', '.join(conditions)}.", "matches": []}

    # 9. Fallback to existing smart search
    search_result = search_chunks(SearchRequest(query=question))
    matches = search_result["matches"]

    if not matches:
        return {"answer": "I could not find the answer in the provided documents.", "matches": []}

    patient_nums = sorted(set(m.get("patient_number") for m in matches if m.get("patient_number")))
    if patient_nums:
        answer = f"I found information about {', '.join(f'Patient {p}' for p in patient_nums)} in the documents."
    else:
        answer = f"I found {len(matches)} matching records."

    return {"answer": answer, "matches": matches}