import re
import pandas as pd
from data_loader import load_data


def split_tables(table_str):
    """Split compound table names by ','."""
    if not table_str or str(table_str).strip().upper() in ("N/A", "#N/A", "NAN", ""):
        return []
    return [t.strip() for t in str(table_str).split(",") if t.strip()]


def extract_tables_from_answer(answer):
    """Extract actual table names from schema-qualified references (hive.xxx.table)."""
    tables = set()
    # Match hive.xxx.table_name with or without backticks
    for m in re.finditer(r'`?hive\.\w+\.(\w+)`?', answer):
        tables.add(m.group(1))
    return sorted(tables)


def check_tables(df, match_flow2_only=False):
    """Check if answer contains expected_table for flow=2 and flow=3 rows.

    Args:
        match_flow2_only: If True, only match tables for flow=2 (flow=3 skips matching).
    """
    df_flow23 = df[df["flow_parsed"].isin([2, 3])].copy()

    results = []
    for _, row in df_flow23.iterrows():
        flow = row["flow_parsed"]
        answer = str(row.get("answer", ""))
        tables = split_tables(row.get("expected_table"))
        actual_tables = extract_tables_from_answer(answer)

        skip_match = match_flow2_only and flow == 3

        if not tables or skip_match:
            results.append({
                "Question": row["Question"],
                "flow": flow,
                "answer": answer,
                "expected_table": row.get("expected_table"),
                "tables_found": ", ".join(actual_tables),
                "tables_missing": "",
                "match_result": "skip_flow3" if skip_match else "no_expected",
            })
            continue

        actual_lower = {t.lower() for t in actual_tables}
        found = [t for t in tables if t.lower() in actual_lower]
        missing = [t for t in tables if t.lower() not in actual_lower]

        results.append({
            "Question": row["Question"],
            "flow": flow,
            "answer": answer,
            "expected_table": row.get("expected_table"),
            "tables_found": ", ".join(actual_tables),
            "tables_missing": ", ".join(missing),
            "match_result": any(t.lower() in actual_lower for t in tables),
        })

    return pd.DataFrame(results)


def run():
    df = load_data()
    results = check_tables(df)

    matched = results[results["match_result"] == True]
    total = results[~results["match_result"].isin(["no_expected", "skip_flow3"])]
    print("=== Table Check (Flow=2 & Flow=3) ===")
    print(f"Total flow=2,3 rows: {len(results)}")
    print(f"With expected tables: {len(total)}")
    print(f"Matched: {len(matched)}/{len(total)} ({len(matched)/max(len(total),1)*100:.1f}%)")
    return results


if __name__ == "__main__":
    run()
