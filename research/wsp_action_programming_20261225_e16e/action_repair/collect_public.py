import argparse
import hashlib
import json
from pathlib import Path


def identity(path):
    content = path.read_bytes()
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--constraints", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    fitted = json.loads(options.fit.read_bytes())
    evaluated = json.loads(options.evaluation.read_bytes())
    compiled = json.loads(options.constraints.read_bytes())
    assert fitted["completed"] and evaluated["completed"]
    result = {
        "schema": "hepta.wsp.action-comparison.public.e16e.v1",
        "completed": True,
        "fit": fitted,
        "evaluation": {
            name: value for name, value in evaluated.items()
            if name not in ("metrics",)
        },
        "constraint_counts": compiled["counts"],
        "metrics": {
            law: {
                label: {
                    name: {key: value for key, value in metric.items() if key != "exact"}
                    for name, metric in values.items()
                }
                for label, values in candidates.items()
            }
            for law, candidates in evaluated["metrics"].items()
        },
        "lineage": {
            "fit": identity(options.fit),
            "evaluation": identity(options.evaluation),
            "constraint_audit": identity(options.constraints),
            "collector": identity(Path(__file__)),
        },
        "execution_provider": "local single-thread CPU after recorded HeptaRuntime Colab failure",
        "gradient_qualification": "Direct solves use explicit surrogate derivatives and linear algebra. All observed direct projected-gradient fallback counts are zero. Both methods use zero model backpropagation.",
        "comparison_scope": "Matched affine edit-domain objective and radius, not full-model end-to-end training.",
        "data_scope": "Previously exposed finite development177; both transition laws belong to the existing simulated system.",
        "production_adoption": False,
    }
    for method in ("direct", "adam"):
        result[method + "_fit_CPU_seconds"] = sum(
            value["CPU_seconds"] for label, value in fitted["arms"].items()
            if label.endswith("_" + method)
        )
    result["fit_only_adam_over_direct_CPU_ratio"] = result["adam_fit_CPU_seconds"] / result["direct_fit_CPU_seconds"]
    with options.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"completed": True, "public_result": identity(options.output),
                      "fit_only_CPU_ratio": result["fit_only_adam_over_direct_CPU_ratio"]}))


if __name__ == "__main__":
    main()
