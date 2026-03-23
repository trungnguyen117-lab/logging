import argparse
import os
import pandas as pd
from config import REPORT_FILE, REPORT_V2_FILE, REPORT_V3_FILE
from data_loader import load_data, load_data_v2, load_data_v3
from tool_measure_check import check_measures
from tool_table_check import check_tables
from tool_column_check import check_columns
from tool_latency_stats import compute_duration_stats, compute_match_stats

LOG_FILE = os.path.join(os.path.dirname(__file__), "evaluation_log.txt")


def build_summary(measure_results, table_results, duration_stats, judge_results=None, column_results=None):
    """Build summary DataFrame."""
    rows = []

    # Measure check summary
    if not measure_results.empty:
        m_total = measure_results[measure_results["match_result"] != "no_expected"]
        m_matched = measure_results[measure_results["match_result"] == True]
        rows.append({
            "Metric": "Measure Check (Flow=1)",
            "Total": len(m_total),
            "Passed": len(m_matched),
            "Rate (%)": round(len(m_matched) / max(len(m_total), 1) * 100, 1),
        })

    # Table check summary
    if not table_results.empty:
        t_total = table_results[~table_results["match_result"].isin(["no_expected", "skip_flow3"])]
        t_matched = table_results[table_results["match_result"] == True]
        rows.append({
            "Metric": "Table Check (Flow=2,3)",
            "Total": len(t_total),
            "Passed": len(t_matched),
            "Rate (%)": round(len(t_matched) / max(len(t_total), 1) * 100, 1),
        })

    # Column check summary
    if column_results is not None and not column_results.empty:
        c_total = column_results[column_results["column_match"] != "no_expected"]
        c_matched = column_results[column_results["column_match"] == True]
        rows.append({
            "Metric": "Column Check (Flow=2)",
            "Total": len(c_total),
            "Passed": len(c_matched),
            "Rate (%)": round(len(c_matched) / max(len(c_total), 1) * 100, 1),
        })
        ct_total = column_results[column_results["table_match"] != "no_expected"]
        ct_matched = column_results[column_results["table_match"] == True]
        rows.append({
            "Metric": "Table Check - sqlglot (Flow=2)",
            "Total": len(ct_total),
            "Passed": len(ct_matched),
            "Rate (%)": round(len(ct_matched) / max(len(ct_total), 1) * 100, 1),
        })

    # LLM Judge summary
    if judge_results is not None:
        valid_scores = judge_results[judge_results["score"].notna()]
        rows.append({
            "Metric": "LLM Judge Avg Score",
            "Total": len(valid_scores),
            "Passed": f"{valid_scores['score'].mean():.2f}" if len(valid_scores) > 0 else "N/A",
            "Rate (%)": "",
        })

    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Evaluation tools for LLM benchmark")
    parser.add_argument("--skip-llm", action="store_true", help="Skip LLM judge (run only measure check, table check, latency stats)")
    parser.add_argument("--log", action="store_true", help="Export detailed log to evaluation_log.txt")
    parser.add_argument("--match-flow2-only", action="store_true", help="Only match tables for flow=2 (skip flow=3 matching)")
    parser.add_argument("--v2", action="store_true", help="Use output_new_format.xlsx (v2 format)")
    parser.add_argument("--v3", action="store_true", help="Use output_2.xlsx + bitu_silver_sql.xlsx (v3 SQL-only format)")
    args = parser.parse_args()

    print("Loading data...")
    if args.v3:
        df = load_data_v3()
        report_file = REPORT_V3_FILE
        fmt_label = "[V3 format] "
    elif args.v2:
        df = load_data_v2()
        report_file = REPORT_V2_FILE
        fmt_label = "[V2 format] "
    else:
        df = load_data()
        report_file = REPORT_FILE
        fmt_label = ""
    print(f"{fmt_label}Loaded {len(df)} rows\n")

    # Tool 1: Measure Check
    print("--- Tool 1: Measure/Cube Check ---")
    measure_results = check_measures(df)
    if measure_results.empty:
        print("No flow=1 rows found, skipping.\n")
    else:
        m_total = measure_results[measure_results["match_result"] != "no_expected"]
        m_matched = measure_results[measure_results["match_result"] == True]
        print(f"Flow=1 rows: {len(measure_results)}")
        print(f"Matched: {len(m_matched)}/{len(m_total)} ({len(m_matched)/max(len(m_total),1)*100:.1f}%)\n")

    # Tool 2: Table & Column Check
    table_results = pd.DataFrame()
    column_results = None
    if args.v3:
        # V3: use sqlglot for both table and column matching
        print("--- Tool 2: Table & Column Check (sqlglot) ---")
        column_results = check_columns(df)
        if column_results.empty:
            print("No flow=2 rows found, skipping.\n")
        else:
            ct_total = column_results[column_results["table_match"] != "no_expected"]
            ct_matched = column_results[column_results["table_match"] == True]
            c_total = column_results[column_results["column_match"] != "no_expected"]
            c_matched = column_results[column_results["column_match"] == True]
            print(f"Table match:  {len(ct_matched)}/{len(ct_total)} ({len(ct_matched)/max(len(ct_total),1)*100:.1f}%)")
            print(f"Column match: {len(c_matched)}/{len(c_total)} ({len(c_matched)/max(len(c_total),1)*100:.1f}%)\n")
    else:
        # V1/V2: use regex table check
        print("--- Tool 2: Table Check ---")
        table_results = check_tables(df, match_flow2_only=args.match_flow2_only)
        if table_results.empty:
            print("No flow=2,3 rows found, skipping.\n")
        else:
            t_total = table_results[~table_results["match_result"].isin(["no_expected", "skip_flow3"])]
            t_matched = table_results[table_results["match_result"] == True]
            print(f"Flow=2,3 rows: {len(table_results)}")
            print(f"Matched: {len(t_matched)}/{len(t_total)} ({len(t_matched)/max(len(t_total),1)*100:.1f}%)\n")

    # Tool 3: Duration Stats + Match Stats
    print("--- Tool 3: Duration Statistics ---")
    duration_stats = compute_duration_stats(df)
    print(duration_stats.to_string())
    print()

    print("--- Match Statistics ---")
    match_stats = compute_match_stats(df, measure_results, table_results)
    print(match_stats.to_string(index=False))
    print()

    # Tool 4: LLM Judge
    judge_results = None
    if not args.skip_llm:
        from tool_llm_judge import run_llm_judge
        print("--- Tool 4: LLM as Judge ---")
        judge_results = run_llm_judge(df)
        valid_scores = judge_results[judge_results["score"].notna()]
        if len(valid_scores) > 0:
            print(f"Average score: {valid_scores['score'].mean():.2f}")
            print(f"Score distribution:\n{valid_scores['score'].value_counts().sort_index()}\n")
    else:
        print("--- Skipping LLM Judge (--skip-llm) ---\n")

    # Build summary
    summary = build_summary(measure_results, table_results, duration_stats, judge_results, column_results)

    # Write report
    print(f"Writing report to {report_file}...")
    with pd.ExcelWriter(report_file, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False)
        match_stats.to_excel(writer, sheet_name="Match Stats", index=False)
        if not measure_results.empty:
            measure_results.to_excel(writer, sheet_name="Measure Check", index=False)
        if not table_results.empty:
            table_results.to_excel(writer, sheet_name="Table Check", index=False)
        if column_results is not None and not column_results.empty:
            column_results.to_excel(writer, sheet_name="Column Check", index=False)
        duration_stats.to_excel(writer, sheet_name="Duration Stats")
        if judge_results is not None:
            judge_results.to_excel(writer, sheet_name="LLM Judge", index=False)

    # Export detailed log
    if args.log:
        write_log(df, measure_results, table_results, duration_stats, match_stats, judge_results)
        print(f"Log written to {LOG_FILE}")

    print("Done!")


def write_log(df, measure_results, table_results, duration_stats, match_stats, judge_results=None):
    """Write detailed evaluation log to txt for easy visualization."""
    sep = "=" * 80
    sub_sep = "-" * 60

    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.write(f"{sep}\n")
        f.write("EVALUATION LOG\n")
        f.write(f"{sep}\n\n")

        # --- Section 1: Measure Check (Flow=1) ---
        f.write(f"{sep}\n")
        f.write("MEASURE/CUBE CHECK (Flow=1)\n")
        f.write(f"{sep}\n\n")

        df_flow1 = df[df["flow_parsed"] == 1]
        for i, (_, row) in enumerate(df_flow1.iterrows(), 1):
            q = row["Question"]
            # Find matching measure result
            mr = measure_results[measure_results["Question"] == q]
            if mr.empty:
                continue
            mr = mr.iloc[0]

            f.write(f"[{i}] Question: {q}\n")
            f.write(f"    Expected Measure: {mr['expected_measure_cube']}\n")
            f.write(f"    Answer (truncated):\n")
            answer_lines = str(row.get("answer", ""))[:500].split("\n")
            for line in answer_lines:
                f.write(f"      | {line}\n")
            f.write(f"    Measures Found:   {mr['measures_found']}\n")
            f.write(f"    Measures Missing: {mr['measures_missing']}\n")
            f.write(f"    Result: {'PASS' if mr['match_result'] == True else 'FAIL' if mr['match_result'] == False else 'SKIP'}\n")
            f.write(f"{sub_sep}\n")

        m_total = measure_results[measure_results["match_result"] != "no_expected"]
        m_matched = measure_results[measure_results["match_result"] == True]
        f.write(f"\nSummary: {len(m_matched)}/{len(m_total)} matched ({len(m_matched)/max(len(m_total),1)*100:.1f}%)\n\n")

        # --- Section 2: Table Check (Flow=2,3) ---
        f.write(f"{sep}\n")
        f.write("TABLE CHECK (Flow=2,3)\n")
        f.write(f"{sep}\n\n")

        df_flow23 = df[df["flow_parsed"].isin([2, 3])]
        for i, (_, row) in enumerate(df_flow23.iterrows(), 1):
            q = row["Question"]
            flow = row["flow_parsed"]
            tr = table_results[table_results["Question"] == q]
            if tr.empty:
                continue
            tr = tr.iloc[0]

            f.write(f"[{i}] Flow={int(flow)} | Question: {q}\n")
            f.write(f"    Expected Table: {tr['expected_table']}\n")
            f.write(f"    Answer (truncated):\n")
            answer_lines = str(row.get("answer", ""))[:500].split("\n")
            for line in answer_lines:
                f.write(f"      | {line}\n")
            f.write(f"    Tables Found:   {tr['tables_found']}\n")
            f.write(f"    Tables Missing: {tr['tables_missing']}\n")
            f.write(f"    Result: {'PASS' if tr['match_result'] == True else 'FAIL' if tr['match_result'] == False else 'SKIP'}\n")
            f.write(f"{sub_sep}\n")

        t_total = table_results[~table_results["match_result"].isin(["no_expected", "skip_flow3"])]
        t_matched = table_results[table_results["match_result"] == True]
        f.write(f"\nSummary: {len(t_matched)}/{len(t_total)} matched ({len(t_matched)/max(len(t_total),1)*100:.1f}%)\n\n")

        # --- Section 3: Match Stats ---
        f.write(f"{sep}\n")
        f.write("MATCH STATISTICS\n")
        f.write(f"{sep}\n\n")
        f.write(match_stats.to_string(index=False))
        f.write("\n\n")

        # --- Section 4: Duration Stats ---
        f.write(f"{sep}\n")
        f.write("DURATION STATISTICS\n")
        f.write(f"{sep}\n\n")
        f.write(duration_stats.to_string())
        f.write("\n\n")

        # --- Section 5: LLM Judge (if available) ---
        if judge_results is not None:
            f.write(f"{sep}\n")
            f.write("LLM JUDGE\n")
            f.write(f"{sep}\n\n")

            for i, (_, jr) in enumerate(judge_results.iterrows(), 1):
                f.write(f"[{i}] Flow={jr['flow']} | Score={jr['score']} | Question: {jr['Question']}\n")
                f.write(f"    Reasoning: {jr['reasoning']}\n")
                f.write(f"{sub_sep}\n")

            valid_scores = judge_results[judge_results["score"].notna()]
            if len(valid_scores) > 0:
                f.write(f"\nAverage Score: {valid_scores['score'].mean():.2f}\n")
                f.write(f"Distribution:\n{valid_scores['score'].value_counts().sort_index().to_string()}\n")


if __name__ == "__main__":
    main()
