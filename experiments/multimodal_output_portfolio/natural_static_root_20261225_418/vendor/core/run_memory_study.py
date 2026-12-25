"""Entrypoint: verify the published closure before importing scientific code."""
import argparse
import json
from memory_bootstrap import bootstrap


def arguments():
    parser = argparse.ArgumentParser()
    for name in ("upstream-root", "environment-lock", "environment-lock-sha256",
                 "source-manifest-sha256", "freeze-commit", "bank-root", "head8",
                 "head8-layout", "output"):
        parser.add_argument("--"+name, required=True)
    return parser.parse_args()


if __name__ == "__main__":
    args = arguments()
    engine, admission = bootstrap(args)
    from memory_study import run
    result = run(args, engine, admission)
    print(json.dumps({"completed": result["completed"], "selected": result["selection"]["selected_name"],
                      "wall_seconds": result["wall_seconds"]}, sort_keys=True))
