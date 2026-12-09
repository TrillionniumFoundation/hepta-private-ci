"""Account for the measured offline evidence costs separately from deployed policy charges."""
import json
import sys
from pathlib import Path

result, score = map(Path, sys.argv[1:])
rows = [json.loads(line) for line in (result/"observations.jsonl").read_text().splitlines()]
summary = json.loads((score/"summary.json").read_text())
parts = {}
for split in ("train","validation","test"):
    cohort = [row for row in rows if row["split"] == split]
    stages = {}
    for stage in ("initial","gate","after"):
        data = [row[stage] for row in cohort]
        stages[stage] = {
            "forwards":len(data), "input_tokens":sum(d["input_tokens"] for d in data),
            "observed_forward_s":sum(d["wall_ns"] for d in data)/1e9,
            "observed_forward_process_cpu_s":sum(d["cpu_ns"] for d in data)/1e9,
        }
    parts[split] = {"cases":len(cohort),"stages":stages,"actual_sql_calls":2*len(cohort),
                    "actual_sql_s":sum(row[stage]["wall_ns"] for row in cohort for stage in ("initial_tool","optional_tool"))/1e9}
assert sum(x["input_tokens"] for split in parts.values() for x in split["stages"].values()) == json.loads((result/"costs.json").read_text())["input_tokens"]
policies = summary["test"]["policies"]
costs = lambda p: policies[p]["minimum_policy_cost"]
contrasts = {}
for a, b in [("budget_value","budget_missing"),("budget_value","budget_ordinary"),
             ("budget_value","budget_entropy"),("always","never"),("ordinary_model","never")]:
    x,y = costs(a),costs(b)
    contrasts[a+" minus "+b] = {
        "correct_delta":policies[a]["correct"]-policies[b]["correct"],
        **{k:x[k]-y[k] for k in ("tool_reads","model_forwards","input_tokens","sum_observed_forward_s","sum_observed_sql_s")}
    }
out = {"all_actual_materialization":parts,"counterfactual_minimum_cost_delta":contrasts,
       "scope":"Stage timers start after tokenization. Policy totals use observed counterfactual phase times and exclude the Python policy evaluation/real concurrent service. The 32 training items needed all three forwards to construct the frozen supervised signals. No external monetary rate was observed."}
(score/"empirical_cost_breakdown.json").write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
