import pandas as pd
from data_loader import load_data


def compute_duration_stats(df):
    """Compute duration statistics grouped by flow. Unit: seconds (s)."""
    # Convert duration_ms to seconds
    df = df.copy()
    df["duration_s"] = df["duration_ms"] / 1000.0

    stats = df.groupby("flow_parsed")["duration_s"].agg(
        ["count", "mean", "median", "min", "max", "std"]
    )
    # Add total row
    total = df["duration_s"].agg(["count", "mean", "median", "min", "max", "std"])
    stats.loc["ALL"] = total
    stats = stats.round(3)
    stats.index.name = "flow"
    # Rename columns with unit (s)
    stats.columns = ["count", "mean (s)", "median (s)", "min (s)", "max (s)", "std (s)"]
    return stats


def compute_match_stats(df, measure_results, table_results):
    """Compute match rate: measure matched/total flow=1, table matched/total flow=2+3."""
    rows = []

    # Measure match rate
    total_flow1 = len(df[df["flow_parsed"] == 1])
    m_matched_count = 0
    if not measure_results.empty:
        m_matched_count = len(measure_results[measure_results["match_result"] == True])
    rows.append({
        "Check": "Measure/Cube (Flow=1)",
        "Matched": m_matched_count,
        "Total Flow": total_flow1,
        "Match Rate (%)": round(m_matched_count / max(total_flow1, 1) * 100, 1),
    })

    # Table match rate
    total_flow23 = len(df[df["flow_parsed"].isin([2, 3])])
    if not table_results.empty:
        t_matched = table_results[table_results["match_result"] == True]
        rows.append({
            "Check": "Table (Flow=2,3)",
            "Matched": len(t_matched),
            "Total Flow": total_flow23,
            "Match Rate (%)": round(len(t_matched) / max(total_flow23, 1) * 100, 1),
        })

    return pd.DataFrame(rows)


def run():
    df = load_data()
    stats = compute_duration_stats(df)
    print("=== Duration Statistics by Flow ===")
    print(stats.to_string())
    print()
    return stats


if __name__ == "__main__":
    run()
