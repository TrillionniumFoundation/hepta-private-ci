"""Compile a compact direct-weight patch. Requires no sample data."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from flow import DEPTH, DRIVE, DT, E, GAIN, REST, SCALE, STATE, tangent_matrix
from pen_cell import compile_head
from stem import fingerprint

HERE = Path(__file__).resolve().parent


def build():
    head = compile_head("paired", True)
    tangent = tangent_matrix(8)
    plus, minus = (np.linalg.solve(np.eye(8)-s*GAIN*tangent, np.eye(8)) for s in (1., -1.))
    d = 1/(1+GAIN*tangent[0, 0])
    b = head.b/d
    return dict(schema="centered-flow-v1", scope="diagnostic only, do not replace the original head",
                source_head=head.digest(), frame_signs=np.sign(E).astype(int).tolist(),
                frame_divisor=float(np.sqrt(32)), rest_ba=list(REST), dt=DT, depth=DEPTH,
                feedback_gain=GAIN, drive_scale=SCALE, a_step=STATE.tolist(), b_step=DRIVE.tolist(),
                linear_positive=plus.tolist(), linear_negative=minus.tolist(), scale_negative=d,
                bias_only_negative=b.tolist(), bias_only_fingerprint=fingerprint(b))


def check(data):
    reference = json.loads((HERE/"CONTROL.json").read_text())
    assert data == build()
    assert np.array_equal(np.array(data["frame_signs"])/data["frame_divisor"], E)
    head = compile_head("paired", True)
    for key, entry in [("flow_linear", "linear_positive"), ("negative_linear", "linear_negative")]:
        mat = np.array(data[entry])
        new_w = (mat.T@head.w.reshape(-1, 8, 24)).reshape(len(head.w), -1)
        assert fingerprint(new_w, head.b, head.labels) == reference["results"][key]["frozen"]["compiled_head"]
    assert fingerprint(np.array(data["bias_only_negative"])) == reference["results"]["negative_scale"]["frozen"]["bias_only"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    if p.parse_args().check:
        check(json.loads((HERE/"WEIGHTS.json").read_text()))
        print("weights, source head, both linear folds and bias-only edit match")
    else:
        print(json.dumps(build(), ensure_ascii=False, sort_keys=True, allow_nan=False))
