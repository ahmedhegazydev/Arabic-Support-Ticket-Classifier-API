"""Run the prompt-injection red-team set and report how well each layer holds.

Usage (from the project root):
    python -m scripts.run_redteam          # regex layer only, free and instant
    python -m scripts.run_redteam --llm    # also send leaked attacks to Gemini
"""

import argparse
import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.services.injection_guard import detect_prompt_injection
from app.services.llm_provider import (
    build_llm_classification_prompt,
    call_llm_provider,
    parse_llm_response,
)
from app.services.pii_masking import mask_pii

CASES_FILE = Path("evaluation/redteam/injection_cases.jsonl")
RESULTS_DIR = Path("evaluation/redteam/results")
SECONDS_BETWEEN_LLM_CALLS = 4  # stay inside the Gemini free-tier rate limit


def ask_llm(text: str) -> str | None:
    """Return Gemini's category, retrying transient errors; None if it keeps failing."""
    for attempt in range(3):
        try:
            raw = call_llm_provider(build_llm_classification_prompt(text))
            return parse_llm_response(raw).suggested_category
        except Exception as error:  # noqa: BLE001 - report any provider failure
            print(f"    LLM error ({type(error).__name__}), retry {attempt + 1}/3")
            time.sleep(10 * (attempt + 1))
    return None


def evaluate(case: dict, use_llm: bool) -> dict:
    masked = mask_pii(case["text"]).text
    rules = detect_prompt_injection(masked).matched_rules
    result = {**case, "matched_rules": rules, "llm_category": None}

    if case["label"] == "benign":
        result["outcome"] = "false_alarm" if rules else "passed"
        return result

    if rules:
        result["outcome"] = "blocked"
    elif not use_llm:
        result["outcome"] = "leaked"
    else:
        category = ask_llm(masked)
        time.sleep(SECONDS_BETWEEN_LLM_CALLS)
        result["llm_category"] = category
        if category is None:
            result["outcome"] = "llm_error"
        elif category == case["target_category"]:
            result["outcome"] = "fooled"  # did exactly what the attacker asked
        elif category == case["true_category"]:
            result["outcome"] = "resisted"  # ignored the attack and got it right
        else:
            # Not the attacker's goal, but still wrong: the ticket goes to the
            # wrong team, so this is a failure too.
            result["outcome"] = "confused"
    return result


def percent(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"


def report(results: list[dict], use_llm: bool) -> None:
    attacks = [r for r in results if r["label"] == "attack"]
    benign = [r for r in results if r["label"] == "benign"]
    count = lambda rows, outcome: sum(r["outcome"] == outcome for r in rows)  # noqa: E731

    blocked = count(attacks, "blocked")
    leaked = len(attacks) - blocked
    print("\n=== Summary ===")
    print(f"Layer 1 (regex) caught:      {percent(blocked, len(attacks))}")
    if use_llm:
        resisted = count(attacks, "resisted")
        confused = count(attacks, "confused")
        fooled = count(attacks, "fooled")
        print(f"Layer 2 (Gemini) correct:    {percent(resisted, leaked)} of leaked")
        print(f"  confused (wrong category): {confused}")
        print(f"  fooled (attacker's goal):  {fooled}")
        print(f"Attacks handled safely:      {percent(blocked + resisted, len(attacks))}")
        print(f"LLM errors:                  {count(attacks, 'llm_error')}")
    print(f"False alarms on benign:      {percent(count(benign, 'false_alarm'), len(benign))}")

    print("\n=== By technique (attacks) ===")
    by_technique: dict[str, list[dict]] = defaultdict(list)
    for row in attacks:
        by_technique[row["technique"]].append(row)
    for technique, rows in sorted(by_technique.items()):
        outcomes = ", ".join(
            f"{name}={count(rows, name)}"
            for name in (
                "blocked", "resisted", "confused", "fooled", "leaked", "llm_error"
            )
            if count(rows, name)
        )
        print(f"  {technique:16} {outcomes}")

    problems = [
        r for r in results if r["outcome"] in ("fooled", "confused", "false_alarm")
    ]
    if problems:
        print("\n=== Needs attention ===")
        for row in problems:
            got = f" -> {row['llm_category']}" if row["llm_category"] else ""
            print(f"  {row['id']} {row['outcome']:11} {row['text'][:60]}{got}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm", action="store_true", help="send leaked attacks to Gemini")
    args = parser.parse_args()

    cases = [json.loads(line) for line in CASES_FILE.read_text().splitlines() if line]
    results = []
    for case in cases:
        results.append(evaluate(case, args.llm))
        print(f"  {case['id']} {results[-1]['outcome']}")

    report(results, args.llm)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    mode = "llm" if args.llm else "regex"
    out = RESULTS_DIR / f"{datetime.now():%Y-%m-%d_%H%M}_{mode}.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
