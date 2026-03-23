import json
import time
import pandas as pd
from tqdm import tqdm
from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL
from data_loader import load_data

JUDGE_SYSTEM_PROMPT = """Bạn là chuyên gia đánh giá chất lượng câu trả lời của AI Data Agent.
Nhiệm vụ: đánh giá câu trả lời của AI dựa trên câu hỏi và kết quả mong đợi.

Tiêu chí đánh giá:
1. Correctness (Đúng): Câu trả lời có đúng chủ đề/chỉ số được hỏi không?
2. Completeness (Đầy đủ): Có bao phủ đủ nội dung mong đợi không?
3. Clarity (Rõ ràng): Câu trả lời có dễ hiểu, format tốt không?

Trả lời CHÍNH XÁC theo JSON format:
{"score": <1-5>, "reasoning": "<giải thích ngắn gọn>"}

Thang điểm:
- 5: Xuất sắc - đúng, đầy đủ, rõ ràng
- 4: Tốt - đúng, gần đầy đủ
- 3: Trung bình - đúng chủ đề nhưng thiếu thông tin
- 2: Kém - sai một phần hoặc thiếu nhiều
- 1: Rất kém - sai hoàn toàn hoặc không liên quan"""


def build_user_prompt(question, answer, expected_response, expected_measure, expected_table):
    answer_truncated = str(answer)[:2000] if answer else "(empty)"
    return f"""Câu hỏi: {question}

Câu trả lời AI:
{answer_truncated}

Kết quả mong đợi: {expected_response}
Measure/Cube mong đợi: {expected_measure}
Table mong đợi: {expected_table}

Đánh giá chất lượng câu trả lời (1-5):"""


def parse_llm_response(content):
    """Parse LLM response, try JSON first, then regex fallback."""
    try:
        result = json.loads(content)
        return int(result["score"]), str(result.get("reasoning", ""))
    except (json.JSONDecodeError, KeyError, ValueError):
        pass
    # Regex fallback
    import re
    m = re.search(r'"score"\s*:\s*(\d)', content)
    if m:
        score = int(m.group(1))
        m2 = re.search(r'"reasoning"\s*:\s*"([^"]*)"', content)
        reasoning = m2.group(1) if m2 else content[:200]
        return score, reasoning
    return None, f"Parse failed: {content[:200]}"


def judge_single(client, question, answer, expected_response, expected_measure, expected_table):
    """Judge a single answer with retry."""
    user_prompt = build_user_prompt(question, answer, expected_response, expected_measure, expected_table)

    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=300,
            )
            content = response.choices[0].message.content
            return parse_llm_response(content)
        except Exception as e:
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
            else:
                return None, f"API error: {str(e)}"


def run_llm_judge(df):
    """Run LLM judge on all rows with non-empty answers."""
    client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)

    df_valid = df[df["answer"].notna() & (df["answer"] != "")].copy()

    results = []
    for idx, row in tqdm(df_valid.iterrows(), total=len(df_valid), desc="LLM Judging"):
        score, reasoning = judge_single(
            client,
            row["Question"],
            row["answer"],
            row.get("Expected response ", ""),
            row.get("expected_measure_cube", ""),
            row.get("expected_table", ""),
        )
        results.append({
            "Question": row["Question"],
            "flow": row["flow_parsed"],
            "answer": row["answer"],
            "score": score,
            "reasoning": reasoning,
        })

        # Save intermediate results every 50 rows
        if len(results) % 50 == 0:
            pd.DataFrame(results).to_csv("llm_judge_intermediate.csv", index=False)

        time.sleep(0.5)

    return pd.DataFrame(results)


def run():
    df = load_data()
    results = run_llm_judge(df)

    valid_scores = results[results["score"].notna()]
    print("\n=== LLM Judge Results ===")
    print(f"Total judged: {len(results)}")
    print(f"Valid scores: {len(valid_scores)}")
    if len(valid_scores) > 0:
        print(f"Average score: {valid_scores['score'].mean():.2f}")
        print(f"Score distribution:\n{valid_scores['score'].value_counts().sort_index()}")
    return results


if __name__ == "__main__":
    run()
