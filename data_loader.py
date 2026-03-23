import json
import re
import pandas as pd
from config import (OUTPUT_FILE, OUTPUT_SHEET, EXPECTED_FILE, EXPECTED_SHEET,
                    OUTPUT_V2_FILE, OUTPUT_V3_FILE, EXPECTED_V3_FILE)


def parse_flow_from_answer(answer):
    """Parse flow number from answer text using regex."""
    if not answer or not str(answer).strip():
        return None
    m = re.search(r"Flow All\s*-\s*(\d+)", str(answer))
    return int(m.group(1)) if m else None


def load_data():
    """Load output and expected Excel files, parse flow, and merge by RowIndex order.

    RowIndex in output (2-368) maps 1:1 to row order in expected when sorted.
    This avoids cross-join issues with the 1 duplicate question.
    """
    df_output = pd.read_excel(OUTPUT_FILE, sheet_name=OUTPUT_SHEET, engine="openpyxl")
    df_expected = pd.read_excel(EXPECTED_FILE, sheet_name=EXPECTED_SHEET, engine="openpyxl")

    # Parse flow from answer text (more reliable than Excel formula cache)
    df_output["flow_parsed"] = df_output["answer"].apply(parse_flow_from_answer)

    # Sort output by RowIndex to align with expected row order
    df_output = df_output.sort_values("RowIndex").reset_index(drop=True)
    df_expected = df_expected.reset_index(drop=True)

    # Merge by position (1:1 row alignment)
    expected_cols = ["expected_measure_cube", "expected_table",
                     "Expected response ", "expected_sql_silver", "expected_result"]
    for col in expected_cols:
        if col in df_expected.columns:
            df_output[col] = df_expected[col].values

    return df_output


def parse_flow_from_answer_v2(answer):
    """Parse flow number from v2 answer text (format: 'Flow N' without 'All -')."""
    if not answer or not str(answer).strip():
        return None
    m = re.search(r"Flow(?:\s+All)?\s*-?\s*(\d+)", str(answer))
    return int(m.group(1)) if m else None


def load_data_v2():
    """Load v2 output and expected Excel files, merge by Question text.

    Uses occurrence index to handle duplicate questions without cross join.
    """
    df_output = pd.read_excel(OUTPUT_V2_FILE, engine="openpyxl")
    df_expected = pd.read_excel(EXPECTED_FILE, sheet_name=EXPECTED_SHEET, engine="openpyxl")

    # Rename columns to match v1 format
    df_output = df_output.rename(columns={
        "query": "Question",
        "latency_client": "duration_ms",
    })

    # Convert latency from seconds to ms
    df_output["duration_ms"] = df_output["duration_ms"] * 1000

    # Parse flow from answer text
    df_output["flow_parsed"] = df_output["answer"].apply(parse_flow_from_answer_v2)

    # Add occurrence index to avoid cross join on duplicate questions
    df_output["_q_occur"] = df_output.groupby("Question").cumcount()
    df_expected["_q_occur"] = df_expected.groupby("Question").cumcount()

    # Merge by Question + occurrence index
    expected_cols = ["Question", "_q_occur", "expected_measure_cube", "expected_table",
                     "Expected response ", "expected_sql_silver", "expected_result"]
    cols_available = [c for c in expected_cols if c in df_expected.columns]
    df_output = df_output.merge(df_expected[cols_available], on=["Question", "_q_occur"], how="left")
    df_output = df_output.drop(columns=["_q_occur"])

    return df_output


def _parse_tables_json(val):
    """Convert JSON array tables (e.g. '["t1", "t2"]') to comma-separated string."""
    if not val or str(val).strip() in ("", "nan", "NaN"):
        return ""
    try:
        tables = json.loads(str(val))
        if isinstance(tables, list):
            return ", ".join(tables)
    except (json.JSONDecodeError, TypeError):
        pass
    return str(val)


def _extract_tables_from_code(code):
    """Extract table names from expected SQL code (hive.xxx.table_name pattern)."""
    if not code or str(code).strip() in ("", "nan", "NaN"):
        return ""
    tables = sorted(set(re.findall(r'hive\.\w+\.(\w+)', str(code))))
    return ", ".join(tables)


def load_data_v3():
    """Load v3 output (output_2.xlsx) and expected (bitu_silver_sql.xlsx), merge by question text.

    Uses occurrence index to handle duplicate questions without cross join.
    """
    df_output = pd.read_excel(OUTPUT_V3_FILE, engine="openpyxl")
    df_expected = pd.read_excel(EXPECTED_V3_FILE, engine="openpyxl")

    # Rename output columns to match pipeline
    df_output = df_output.rename(columns={
        "query": "Question",
        "latency_client": "duration_ms",
    })
    df_output["duration_ms"] = df_output["duration_ms"] * 1000

    # Parse flow from answer text
    df_output["flow_parsed"] = df_output["answer"].apply(parse_flow_from_answer_v2)

    # Prepare expected: rename and extract tables from code SQL
    df_expected = df_expected.rename(columns={"question": "Question"})
    df_expected["expected_table"] = df_expected["code"].apply(_extract_tables_from_code)

    # Add occurrence index to avoid cross join on duplicate questions
    df_output["_q_occur"] = df_output.groupby("Question").cumcount()
    df_expected["_q_occur"] = df_expected.groupby("Question").cumcount()

    # Merge by Question + occurrence index
    merge_cols = ["Question", "_q_occur", "expected_table"]
    for col in ["code", "source"]:
        if col in df_expected.columns:
            merge_cols.append(col)

    df_output = df_output.merge(df_expected[merge_cols], on=["Question", "_q_occur"], how="left")
    df_output = df_output.drop(columns=["_q_occur"])

    return df_output


if __name__ == "__main__":
    df = load_data()
    print(f"Total rows: {len(df)}")
    print(f"Flow distribution:\n{df['flow_parsed'].value_counts(dropna=False)}")
    print(f"\nColumns: {list(df.columns)}")
