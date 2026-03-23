import re
import pandas as pd
from data_loader import load_data


def split_measures(measure_str):
    """Split compound measures by ',' and '/' to get individual measure names."""
    if not measure_str or str(measure_str).strip().upper() in ("N/A", "#N/A", "NAN", ""):
        return []
    parts = []
    # First split by comma
    for part in str(measure_str).split(","):
        # Then split by '/' for formula-style measures
        for sub in part.split("/"):
            name = sub.strip()
            if name:
                parts.append(name)
    return parts


def extract_measures_from_answer(answer):
    """Extract actual measure names from JSON measures field in answer."""
    measures = set()
    # Match "measures": ["table.measure_name", ...] and extract measure_name
    for m in re.finditer(r'"measures":\s*\[([^\]]+)\]', answer):
        for item in re.finditer(r'"(?:\w+\.)?(\w+)"', m.group(1)):
            measures.add(item.group(1))
    return sorted(measures)


def check_measures(df):
    """Check if answer contains expected_measure_cube for flow=1 rows."""
    df_flow1 = df[df["flow_parsed"] == 1].copy()

    results = []
    for _, row in df_flow1.iterrows():
        measures = split_measures(row.get("expected_measure_cube"))
        answer = str(row.get("answer", ""))
        actual_measures = extract_measures_from_answer(answer)

        if not measures:
            results.append({
                "Question": row["Question"],
                "flow": 1,
                "answer": answer,
                "expected_measure_cube": row.get("expected_measure_cube"),
                "measures_found": ", ".join(actual_measures),
                "measures_missing": "",
                "match_result": "no_expected",
            })
            continue

        actual_lower = {m.lower() for m in actual_measures}
        found = [m for m in measures if m.lower() in actual_lower]
        missing = [m for m in measures if m.lower() not in actual_lower]

        results.append({
            "Question": row["Question"],
            "flow": 1,
            "answer": answer,
            "expected_measure_cube": row.get("expected_measure_cube"),
            "measures_found": ", ".join(actual_measures),
            "measures_missing": ", ".join(missing),
            "match_result": any(m.lower() in actual_lower for m in measures),
        })

    return pd.DataFrame(results)


def run():
    df = load_data()
    results = check_measures(df)

    matched = results[results["match_result"] == True]
    total = results[results["match_result"] != "no_expected"]
    print("=== Measure/Cube Check (Flow=1) ===")
    print(f"Total flow=1 rows: {len(results)}")
    print(f"With expected measures: {len(total)}")
    print(f"Matched: {len(matched)}/{len(total)} ({len(matched)/max(len(total),1)*100:.1f}%)")
    return results


if __name__ == "__main__":
    run()
