"""Saved-posterior binary terminal completion; not real market validation."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip
import hashlib
import json
import resource
import time
import evaluate as core

ROOT = Path(__file__).resolve().parents[1]


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def distribution(law, posterior, actions):
    mass_at = [defaultdict(F) for _ in actions]
    mass_at[0][F(0)] = F(1)
    result = defaultdict(F)
    terminal_paths = 0
    for i, action in enumerate(actions):
        for cost, mass in mass_at[i].items():
            if not mass:
                continue
            if action == 0:
                result[-cost] += mass
                terminal_paths += 1
            elif action in (4, 5):
                p_correct = posterior[i] if action == 5 else 1 - posterior[i]
                result[1 - cost] += mass * p_correct
                result[-1 - cost] += mass * (1 - p_correct)
                terminal_paths += 1
            else:
                for p, child, fee in law["edges"][i][action]:
                    if p:
                        mass_at[child][cost + fee] += mass * p
    result = {r: p for r, p in result.items() if p}
    core.need(sum(result.values(), F(0)) == 1, "completed unit probability")
    return result, terminal_paths


def main():
    wall, cpu = time.monotonic(), time.process_time()
    protocol_raw = (ROOT / "TERMINAL_COMPLETION_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    for path, identity in protocol["inputs"].items():
        core.need(pin(Path(path).read_bytes()) == identity, "input pin " + path)
    world = json.loads(gzip.decompress((ROOT / "inputs/world.json.gz").read_bytes()))
    policies = {name: (ROOT / "inputs" / (name + "_actions.u8")).read_bytes()
                for name in ("r3", "e6")}
    policies["residual"] = (ROOT / "inputs/residual_actions597.u8").read_bytes()[319:]
    findings = {}
    for law_name in ("independent", "learned"):
        raw = world["raw_laws"][law_name]
        law = core.parse_law(raw, world["states"], world["masks"])
        posterior = [F(float(p)) for p in raw["posterior"]]
        completed, rows = {}, {}
        for name, actions in policies.items():
            d, terminal_paths = distribution(law, posterior, actions)
            completed[name] = d
            mean = sum((r * p for r, p in d.items()), F(0))
            original = json.loads((ROOT / "actual" / (law_name + "_" + name + ".json")).read_bytes())
            old_mean = F(original["summary"]["root_value"]["exact"])
            rows[name] = {
                "completed_payoff_distribution": [{"payoff": str(r), "mass": str(p)} for r, p in sorted(d.items())],
                "completed_mean": core.scalar(mean),
                "completed_mean_minus_stored_reward_word_mean": core.scalar(mean - old_mean),
                "model_loss_CVaR95": core.scalar(core.cvar_loss(d, F(95, 100))),
                "model_loss_CVaR99": core.scalar(core.cvar_loss(d, F(99, 100))),
                "terminal_paths": terminal_paths,
            }
        findings[law_name] = {
            "policies": rows,
            "residual_and_e6_complete_distributions_exactly_equal": completed["residual"] == completed["e6"],
            "residual_vs_r3_stoploss": core.compare_risk(completed["r3"], completed["residual"]),
        }
    result = {
        "schema": "hepta.saved-posterior-terminal-completion.result.v1",
        "protocol": pin(protocol_raw), "completed": True,
        "scope": "Exact saved-posterior binary-outcome completion of each frozen finite model; not empirical market or unknown-law tail risk.",
        "prior_scope_correction": "actual/* root_loss_CVaR and payoff_distribution fields use conditional mean terminal rewards. They are conditional-mean proxy distributions, not binary realized-payment distributions.",
        "value_reproduction_unchanged": "The prior 556 E6-minus-R3 exact equalities use original stored reward words and per-row normalization; they remain valid.",
        "laws": findings,
        "cost": {"new_forwards": 0, "new_training": 0, "new_distribution_passes": 6,
                 "cpu_seconds_before_result": time.process_time() - cpu,
                 "wall_seconds_before_result": time.monotonic() - wall,
                 "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "named_counts": dict(core.COUNTS)},
    }
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with (ROOT / "TERMINAL_COMPLETION_RESULT.json").open("xb") as f:
        f.write(raw)
    print(json.dumps({"completed": True, "result": pin(raw), "laws": {
        k: {"residual_equals_e6": v["residual_and_e6_complete_distributions_exactly_equal"],
            "residual_CVaR95": v["policies"]["residual"]["model_loss_CVaR95"]}
        for k, v in findings.items()}}))


if __name__ == "__main__":
    main()
