import os
import re
from dotenv import load_dotenv
from google import genai
from retrieval_service import deduplicate_chunks

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def parse_patient_records(chunks: list[dict]) -> list[dict]:
    records: list[dict] = []

    for chunk in chunks:
        chunk_text = chunk.get("chunk_text", "")
        if not isinstance(chunk_text, str) or not chunk_text.strip():
            continue

        current_record: dict[str, str | int | None] | None = None

        for raw_line in chunk_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if line == "---":
                if current_record and _record_has_content(current_record):
                    records.append(current_record)
                current_record = None
                continue

            if re.match(r"^patient\b", line, flags=re.IGNORECASE):
                if current_record and _record_has_content(current_record):
                    records.append(current_record)

                current_record = {
                    "patient": line,
                    "condition": None,
                    "drug": None,
                    "dosage": None,
                    "frequency": None,
                    "filename": chunk.get("filename"),
                    "chunk_index": chunk.get("chunk_index"),
                }
                continue

            if current_record is None:
                current_record = {
                    "patient": None,
                    "condition": None,
                    "drug": None,
                    "dosage": None,
                    "frequency": None,
                    "filename": chunk.get("filename"),
                    "chunk_index": chunk.get("chunk_index"),
                }

            if ":" not in line:
                continue

            field_name, field_value = line.split(":", 1)
            normalized_field_name = field_name.strip().casefold()
            cleaned_value = field_value.strip()

            if normalized_field_name == "condition":
                current_record["condition"] = cleaned_value or None
            elif normalized_field_name == "drug":
                current_record["drug"] = cleaned_value or None
            elif normalized_field_name == "dosage":
                current_record["dosage"] = cleaned_value or None
            elif normalized_field_name == "frequency":
                current_record["frequency"] = cleaned_value or None

        if current_record and _record_has_content(current_record):
            records.append(current_record)

    return records


def filter_records_by_patient(records: list[dict], patient_reference: str | None) -> list[dict]:
    if not patient_reference:
        return records

    # Use case-insensitive partial matching so minor whitespace or prefix
    # differences (e.g. "Patient 1" vs "Patient 1 ") still match correctly.
    patient_reference_lower = patient_reference.casefold().strip()

    return [
        record
        for record in records
        if isinstance(record.get("patient"), str)
        and patient_reference_lower in record["patient"].casefold().strip()
    ]


def filter_records_by_condition(records: list[dict], condition_reference: str | None) -> list[dict]:
    if not condition_reference:
        return records

    condition_reference_lower = condition_reference.casefold()

    return [
        record
        for record in records
        if isinstance(record.get("condition"), str)
        and record["condition"].casefold() == condition_reference_lower
    ]


def extract_unique_drugs(chunks: list[dict]) -> list[str]:
    records = parse_patient_records(chunks)
    return _extract_unique_drugs_from_records(records)


def _extract_patient_reference(user_query: str) -> str | None:
    match = re.search(r"\bpatient\s+(\d+)\b", user_query, flags=re.IGNORECASE)
    if not match:
        return None

    return f"Patient {match.group(1)}"


def _extract_condition_reference(user_query: str) -> str | None:
    patterns = [
        r"\bpatients?\s+with\s+([^.?,]+)",
        r"\bfor\s+patients?\s+with\s+([^.?,]+)",
        r"\bcondition\s*:\s*([^.?,]+)",
        r"\bwith\s+([^.?,]+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, user_query, flags=re.IGNORECASE)
        if not match:
            continue

        condition_reference = match.group(1).strip()
        if condition_reference:
            return condition_reference

    return None


def _is_drug_question(user_query: str) -> bool:
    query_lower = user_query.casefold()
    drug_keywords = ["drug", "drugs", "medication", "medications", "medicine", "medicines"]
    return any(keyword in query_lower for keyword in drug_keywords)


def _record_has_content(record: dict[str, str | int | None]) -> bool:
    return any(record.get(field_name) for field_name in ["patient", "condition", "drug", "dosage", "frequency"])


def _extract_unique_drugs_from_records(records: list[dict]) -> list[str]:
    unique_drugs: list[str] = []
    seen_drugs: set[str] = set()

    for record in records:
        drug_name = record.get("drug")
        if not isinstance(drug_name, str):
            continue

        cleaned_drug_name = drug_name.strip()
        if len(cleaned_drug_name) < 3:
            continue

        normalized_drug_name = cleaned_drug_name.casefold()
        if normalized_drug_name in seen_drugs:
            continue

        seen_drugs.add(normalized_drug_name)
        unique_drugs.append(cleaned_drug_name)

    return unique_drugs


def _build_context_text(records: list[dict]) -> str:
    context_parts: list[str] = []

    for index, record in enumerate(records, start=1):
        record_lines = [f"Record {index}:"]

        if record.get("patient"):
            record_lines.append(f"Patient: {record['patient']}")
        if record.get("condition"):
            record_lines.append(f"Condition: {record['condition']}")
        if record.get("drug"):
            record_lines.append(f"Drug: {record['drug']}")
        if record.get("dosage"):
            record_lines.append(f"Dosage: {record['dosage']}")
        if record.get("frequency"):
            record_lines.append(f"Frequency: {record['frequency']}")
        if record.get("filename"):
            record_lines.append(f"Filename: {record['filename']}")
        if record.get("chunk_index") is not None:
            record_lines.append(f"Chunk Index: {record['chunk_index']}")

        context_parts.append(
            "\n".join(record_lines)
        )

    return "\n\n".join(context_parts)


def _build_drug_answer(
    drug_names: list[str],
    patient_reference: str | None,
    condition_reference: str | None,
) -> str:
    if not drug_names:
        return "I could not find the answer in the retrieved documents."

    prefix = "Based on the retrieved records"
    if patient_reference:
        prefix = f"{prefix} for {patient_reference}"
    elif condition_reference:
        prefix = f"{prefix} for condition {condition_reference}"

    if len(drug_names) == 1:
        return f"{prefix}, the drug is {drug_names[0]}."

    return f"{prefix}, multiple values found: {', '.join(drug_names)}."


def generate_answer(user_query: str, chunks: list[dict]) -> str:
    unique_chunks = deduplicate_chunks(chunks)
    parsed_records = parse_patient_records(unique_chunks)
    patient_reference = _extract_patient_reference(user_query)
    condition_reference = _extract_condition_reference(user_query)

    # Debug: show what was detected and what was parsed
    print(f"[DEBUG] patient_reference : {patient_reference!r}")
    print(f"[DEBUG] condition_reference: {condition_reference!r}")
    print(f"[DEBUG] parsed_records     : {len(parsed_records)} record(s)")
    for r in parsed_records:
        print(f"        patient={r.get('patient')!r}  condition={r.get('condition')!r}  drug={r.get('drug')!r}")

    filtered_records = filter_records_by_patient(parsed_records, patient_reference)
    filtered_records = filter_records_by_condition(filtered_records, condition_reference)

    print(f"[DEBUG] filtered_records   : {len(filtered_records)} record(s) after patient+condition filter")

    if patient_reference and not filtered_records:
        return f"I could not find any retrieved records for {patient_reference}."

    if condition_reference and not filtered_records:
        return f"I could not find any retrieved records for condition {condition_reference}."

    if parsed_records and not filtered_records:
        return "I could not find the answer in the retrieved documents."

    if _is_drug_question(user_query):
        if filtered_records:
            unique_drugs = _extract_unique_drugs_from_records(filtered_records)
        else:
            unique_drugs = extract_unique_drugs(unique_chunks)

        return _build_drug_answer(unique_drugs, patient_reference, condition_reference)

    records_for_prompt = filtered_records if filtered_records else parsed_records
    if records_for_prompt:
        context_text = _build_context_text(records_for_prompt)
    else:
        context_text = _build_raw_chunk_context(unique_chunks)

    prompt = f"""
You are a medical document question-answering assistant.

Your task is to answer the question using ONLY the provided context.

IMPORTANT RULES:
1. Do NOT use any outside knowledge.
2. Do NOT guess.
3. If the answer is not clearly present, say:
   "I could not find the answer in the provided documents."

4. The question may ask about a specific patient (e.g., Patient 1).
   - You MUST find only that patient's information.
   - Ignore all other patients completely.

5. The context may contain multiple patients mixed together.
   - Carefully identify the correct patient.
   - Extract ONLY the correct patient's drug.

6. If multiple patients are present:
   - DO NOT list multiple drugs
   - DO NOT mix patient data

7. Return ONLY one final answer.

Context:
{context_text}

Question:
{user_query}

Final Answer:
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )

    return response.text.strip() if response.text else "No answer generated."


def _build_raw_chunk_context(chunks: list[dict]) -> str:
    context_parts: list[str] = []

    for index, chunk in enumerate(chunks, start=1):
        context_parts.append(
            "\n".join(
                [
                    f"Chunk {index}:",
                    f"Filename: {chunk.get('filename', 'unknown')}",
                    f"Chunk Index: {chunk.get('chunk_index', 'unknown')}",
                    f"Text: {chunk.get('chunk_text', '')}",
                ]
            )
        )

    return "\n\n".join(context_parts)