import re
import sqlglot
import pandas as pd


def extract_sql_after_flag(answer):
    """Extract clean SQL block after 'Flag: ...' line in answer text."""
    s = str(answer)
    m = re.search(r'Flag:\s*\w+\n\n(.+?)\n\n\S+', s, re.DOTALL)
    if m:
        return m.group(1).strip()
    return None


def get_columns_from_sql(sql):
    """Parse Trino SQL and extract column names using sqlglot."""
    if not sql:
        return set()
    try:
        parsed = sqlglot.parse_one(sql, dialect="trino")
        return {col.name.lower() for col in parsed.find_all(sqlglot.exp.Column)}
    except Exception:
        return set()


def get_tables_from_sql(sql):
    """Parse Trino SQL and extract real table names (exclude CTE aliases) using sqlglot."""
    if not sql:
        return set()
    try:
        parsed = sqlglot.parse_one(sql, dialect="trino")
        # Collect CTE alias names to exclude them
        cte_aliases = set()
        for cte in parsed.find_all(sqlglot.exp.CTE):
            cte_aliases.add(cte.alias.lower())
        return {
            tbl.name.lower()
            for tbl in parsed.find_all(sqlglot.exp.Table)
            if tbl.name.lower() not in cte_aliases
        }
    except Exception:
        return set()


def check_columns(df):
    """Check if answer SQL columns match expected SQL columns for flow=2 rows.

    Extracts SQL from answer (after Flag line) and from expected code column,
    parses both with sqlglot (Trino dialect), and compares column sets.
    """
    df_flow2 = df[df["flow_parsed"] == 2].copy()

    results = []
    for _, row in df_flow2.iterrows():
        answer = str(row.get("answer", ""))
        expected_code = str(row.get("code", ""))

        answer_sql = extract_sql_after_flag(answer)
        answer_cols = get_columns_from_sql(answer_sql)
        answer_tables = get_tables_from_sql(answer_sql)

        expected_cols = get_columns_from_sql(expected_code)
        expected_tables = get_tables_from_sql(expected_code)

        # Column match: check if expected columns are subset of answer columns
        if not expected_cols:
            match_result = "no_expected"
            cols_found = sorted(answer_cols)
            cols_missing = []
        else:
            cols_found = sorted(answer_cols & expected_cols)
            cols_missing = sorted(expected_cols - answer_cols)
            match_result = expected_cols.issubset(answer_cols)

        # Table match
        if not expected_tables:
            table_match = "no_expected"
            tables_found = sorted(answer_tables)
            tables_missing = []
        else:
            tables_found = sorted(answer_tables & expected_tables)
            tables_missing = sorted(expected_tables - answer_tables)
            table_match = expected_tables.issubset(answer_tables)

        results.append({
            "Question": row["Question"],
            "flow": row["flow_parsed"],
            "answer_sql": answer_sql or "",
            "expected_code": expected_code,
            "answer_columns": ", ".join(sorted(answer_cols)),
            "expected_columns": ", ".join(sorted(expected_cols)),
            "columns_matched": ", ".join(cols_found),
            "columns_missing": ", ".join(cols_missing),
            "column_match": match_result,
            "answer_tables": ", ".join(sorted(answer_tables)),
            "expected_tables": ", ".join(sorted(expected_tables)),
            "tables_missing": ", ".join(tables_missing),
            "table_match": table_match,
        })

    return pd.DataFrame(results)
