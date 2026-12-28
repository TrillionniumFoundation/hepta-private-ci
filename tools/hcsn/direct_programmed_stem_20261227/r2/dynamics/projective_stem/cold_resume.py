"""One bounded cold continuation in a fresh process; caller scope is mandatory."""
import argparse
import json
from pathlib import Path

from artifact import canonical
from projective_model import load_model


def resume(weights, request, output, scope):
    raw = Path(request).read_bytes()
    if len(raw) > 65536:
        raise ValueError("cold request exceeds its bound")
    value = json.loads(raw)
    if type(value) is not dict or set(value) != {"schema", "model_identity", "snapshot", "raw_q24", "price_profile"} or value["schema"] != "hcsn.projective-cold-call.v1":
        raise ValueError("invalid cold request fields")
    model = load_model(weights, device="cpu", expected_identity=value["model_identity"])
    state = model.restore(value["snapshot"], scope)
    result = model(value["raw_q24"], value["price_profile"], state)
    model.verify_weight_identity()
    body = dict(schema="hcsn.projective-cold-response.v1", model_identity=model.identity,
        posterior=result["posterior"].cpu().tolist(), feature_q24=result["feature_q24"].cpu().tolist(),
        selected_action=result["selected_action"].cpu().tolist(), snapshot=model.snapshot(result["state"]))
    with Path(output).open("xb") as f:
        f.write(canonical(body) + b"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "request", "output", "scope"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    resume(args.weights, args.request, args.output, args.scope)
