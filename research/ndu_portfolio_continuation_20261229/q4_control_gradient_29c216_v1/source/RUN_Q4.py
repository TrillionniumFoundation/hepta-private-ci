"""Root-owned local producer entry; no experiment runs at import."""
import argparse
from q4_bounded_runtime import dispatch, encoded, read_file, need, pin


def body(runtime):
    from q4_suite import produce, INPUT_SHA
    from q4_negatives import create
    raw, _ = read_file(runtime.source / "FIXED_INPUTS.json", 65536)
    need(pin(raw)["sha256"] == INPUT_SHA, "Frozen thirteen-point complete input")
    runtime.emit("FIXED_INPUTS.original.json", raw)
    index = produce(raw, runtime.emit, runtime.clock.work)
    runtime.emit("MATH_INDEX.json", encoded(index))
    negatives = create(runtime)
    return {"schema": "ndu.q4.producer-result.v1", "passed": True,
            "meaning": "All producer originals complete; independent saved admission still required",
            "math_index": runtime.written["MATH_INDEX.json"], "summary": runtime.written["SUMMARY.json"],
            "negative_index": runtime.written["NEGATIVE_INDEX.json"], "negative_count": negatives["count"],
            "negative_status": "CREATED_NOT_VERIFIED", "input_points": 13, "complete_value_tables": 18,
            "actual_admission": None, "trained_real_model_or_media": False}


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "source-sha", "review", "review-sha"):
        parser.add_argument("--" + name, required=True)
    return dispatch("producer", parser.parse_args(), body)


if __name__ == "__main__":
    raise SystemExit(main())
