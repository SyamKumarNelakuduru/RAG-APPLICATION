from sqlalchemy import text
from database import SessionLocal


def _rows_to_dicts(rows):
    return [dict(row._mapping) for row in rows]


def get_patient_by_number(patient_number: int):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT
                id,
                document_id,
                chunk_index,
                chunk_text,
                patient_number,
                patient_id,
                condition,
                drug,
                dosage,
                frequency
            FROM chunks
            WHERE patient_number = :patient_number
            LIMIT 1
        """)
        row = db.execute(sql, {"patient_number": patient_number}).fetchone()
        return dict(row._mapping) if row else None
    finally:
        db.close()


def get_patients_by_numbers(patient_numbers: list[int]):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT
                id,
                document_id,
                chunk_index,
                chunk_text,
                patient_number,
                patient_id,
                condition,
                drug,
                dosage,
                frequency
            FROM chunks
            WHERE patient_number = ANY(:patient_numbers)
            ORDER BY patient_number ASC
        """)
        rows = db.execute(sql, {"patient_numbers": patient_numbers}).fetchall()
        return _rows_to_dicts(rows)
    finally:
        db.close()


def get_patients_by_condition(condition: str):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT
                id,
                document_id,
                chunk_index,
                chunk_text,
                patient_number,
                patient_id,
                condition,
                drug,
                dosage,
                frequency
            FROM chunks
            WHERE LOWER(condition) = LOWER(:condition)
            ORDER BY patient_number ASC
        """)
        rows = db.execute(sql, {"condition": condition}).fetchall()
        return _rows_to_dicts(rows)
    finally:
        db.close()


def get_patients_by_drug(drug: str):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT
                id,
                document_id,
                chunk_index,
                chunk_text,
                patient_number,
                patient_id,
                condition,
                drug,
                dosage,
                frequency
            FROM chunks
            WHERE LOWER(drug) = LOWER(:drug)
            ORDER BY patient_number ASC
        """)
        rows = db.execute(sql, {"drug": drug}).fetchall()
        return _rows_to_dicts(rows)
    finally:
        db.close()


def count_patients_by_condition(condition: str):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT COUNT(*) AS total
            FROM chunks
            WHERE LOWER(condition) = LOWER(:condition)
        """)
        row = db.execute(sql, {"condition": condition}).fetchone()
        return int(row.total) if row else 0
    finally:
        db.close()


def count_patients_by_drug(drug: str):
    db = SessionLocal()
    try:
        sql = text("""
            SELECT COUNT(*) AS total
            FROM chunks
            WHERE LOWER(drug) = LOWER(:drug)
        """)
        row = db.execute(sql, {"drug": drug}).fetchone()
        return int(row.total) if row else 0
    finally:
        db.close()


def list_all_drugs():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT DISTINCT drug
            FROM chunks
            WHERE drug IS NOT NULL
            ORDER BY drug ASC
        """)
        rows = db.execute(sql).fetchall()
        return [row.drug for row in rows if row.drug]
    finally:
        db.close()


def list_all_conditions():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT DISTINCT condition
            FROM chunks
            WHERE condition IS NOT NULL
            ORDER BY condition ASC
        """)
        rows = db.execute(sql).fetchall()
        return [row.condition for row in rows if row.condition]
    finally:
        db.close()


def get_summary_stats():
    db = SessionLocal()
    try:
        total_sql = text("""
            SELECT COUNT(*) AS total_patients
            FROM chunks
            WHERE patient_number IS NOT NULL
        """)
        total_row = db.execute(total_sql).fetchone()

        conditions_sql = text("""
            SELECT DISTINCT condition
            FROM chunks
            WHERE condition IS NOT NULL
            ORDER BY condition ASC
        """)
        condition_rows = db.execute(conditions_sql).fetchall()

        drugs_sql = text("""
            SELECT DISTINCT drug
            FROM chunks
            WHERE drug IS NOT NULL
            ORDER BY drug ASC
        """)
        drug_rows = db.execute(drugs_sql).fetchall()

        return {
            "total_patients": int(total_row.total_patients) if total_row else 0,
            "conditions": [row.condition for row in condition_rows if row.condition],
            "drugs": [row.drug for row in drug_rows if row.drug],
        }
    finally:
        db.close()


def get_least_used_drug():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT drug, COUNT(*) AS usage_count
            FROM chunks
            WHERE drug IS NOT NULL
            GROUP BY drug
            ORDER BY usage_count ASC, drug ASC
            LIMIT 1
        """)
        row = db.execute(sql).fetchone()
        return dict(row._mapping) if row else None
    finally:
        db.close()


def get_most_used_drug():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT drug, COUNT(*) AS usage_count
            FROM chunks
            WHERE drug IS NOT NULL
            GROUP BY drug
            ORDER BY usage_count DESC, drug ASC
            LIMIT 1
        """)
        row = db.execute(sql).fetchone()
        return dict(row._mapping) if row else None
    finally:
        db.close()


def get_most_common_condition():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT condition, COUNT(*) AS condition_count
            FROM chunks
            WHERE condition IS NOT NULL
            GROUP BY condition
            ORDER BY condition_count DESC, condition ASC
            LIMIT 1
        """)
        row = db.execute(sql).fetchone()
        return dict(row._mapping) if row else None
    finally:
        db.close()


def get_least_common_condition():
    db = SessionLocal()
    try:
        sql = text("""
            SELECT condition, COUNT(*) AS condition_count
            FROM chunks
            WHERE condition IS NOT NULL
            GROUP BY condition
            ORDER BY condition_count ASC, condition ASC
            LIMIT 1
        """)
        row = db.execute(sql).fetchone()
        return dict(row._mapping) if row else None
    finally:
        db.close()