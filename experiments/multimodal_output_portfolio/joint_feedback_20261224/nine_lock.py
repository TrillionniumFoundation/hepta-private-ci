"""Freeze all relevant local Python imports, fitted plans, input coverage and native fingerprints."""
import ast
import json
from pathlib import Path
import sys
from verify_spoken import read, require, sources
from verify_ewt import sha

START = """nine nine_lock nine_eval verify_nine syntax_eval syntax_compare
filtered_live filtered_eval verify_filtered shield_live verify_shield
exchange_live exchange_eval exchange_margins verify_exchange
switching_live switching_eval verify_switching boundary_live boundary_eval
verify_boundary cushion_live verify_cushion verify_syntax""".split()
INPUT = """NINE.md nine_test.sh SYNTAX.md SYNTAX_TRAIN.md FILTERED.md SHIELD.md EXCHANGE.md
SWITCHING.md BOUNDARY.md CUSHION.md spoken-train-panel.json spoken-dev-panel.json spoken-test-panel.json
syntax-fits.json filtered-train.json filtered-plans.json shield-dev.json shield-round.json
exchange-fits.json switching-plans.json switching-bounds.json boundary-fits.json cushion-plans.json
circulate.hia circulate-build.json debit.hia debit-build.json circulate-checks.json
cone-prices.json switching-dev-scores.json cushion-dev-live.json boundary-dev-scores.json""".split()


def gather():
    keys = set(INPUT)
    stack = [s+".py" for s in START]
    while stack:
        k = stack.pop()
        if k in keys:
            continue
        keys.add(k)
        tree = ast.parse(Path(k).read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                items = [s.name for s in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                items = [node.module]
            else:
                items = []
            for name in items:
                file = name.split(".")[0]+".py"
                if Path(file).is_file() and file not in keys:
                    stack.append(file)
    return dict(n=8878, persons=9, seeds=[6101, 6102, 6103], sources={k: sha(k) for k in sorted(keys)})


def check():
    fixed = read("nine-lock.json")
    sources(fixed)
    require(fixed == gather())
    print("locked", len(fixed["sources"]), "sources")


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        require(not any(Path(".").glob("*-test-live.json")) and not Path("syntax-test-eval.json").exists()
                and not Path("syntax-test-base.json").exists() and not Path("nine-test.json").exists())
        record = gather()
        with open("nine-lock.json", "x") as f:
            json.dump(record, f, sort_keys=True, indent=2)
            f.write("\n")
    check()
