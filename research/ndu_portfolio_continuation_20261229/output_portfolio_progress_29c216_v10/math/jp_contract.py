"""Joint finite search input, policy identity and bounded metadata only."""
from fractions import Fraction
import hashlib
import json
import dc_contract as Parent

F = Fraction
OPERATOR = Parent.OPERATOR
EXPERIMENT = "ndu.q4.gamma1.policy-parameter-grid.v1"
PARENT_MF = "f030585868aaffff9d581d52a052c89fe566fc037c8955cf746ad428bf6f8512"
INPUT_BYTES = 892
INPUT_SHA = "f6e19761af9a7c884af4db6a6aa10d1f6c8bcf31663c221f4d632c7f9c43b616"
FILE_CAP = 32 << 20
TOTAL_CAP = 512 << 20
LOGICAL_CAP = 128
POINT_BUDGET = 1024
MAX_SELECTED_FLOWS = 52
ZERO = F(0)
need, same, pin = Parent.need, Parent.same, Parent.pin


def registry(joint_raw, duration_raw, physical_raw):
    need(pin(joint_raw) == {"bytes": INPUT_BYTES, "sha256": INPUT_SHA}, "Unique joint input")
    need(pin(physical_raw) == {"bytes": 14846, "sha256": Parent.PHYSICAL_INPUT_SHA}, "Complete physical input")
    return Parent.inputs(duration_raw)


def policy_identity(choices):
    need(type(choices) is dict and len(choices) == 564 and
         all(type(k) is str and type(v) is str for k,v in choices.items()), "Full finite history policy")
    raw=(json.dumps({"schema":"ndu.q4.complete-history-policy.v1", "choices":choices},
                    sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")
    return {"schema":"ndu.q4.complete-history-policy-identity.v1", **pin(raw),
            "complete_nodes":564,"runtime_observation":"current request and already occurred history",
            "future_labels_online":False}


def state(theta, choices, generation, theta_id):
    return {"schema":"ndu.q4.joint-reference-state.v1", "experiment":EXPERIMENT,
            "operator_id":OPERATOR,"generation":generation,"theta_id":theta_id,"theta":theta,
            "gamma":F(1),"h":F(1,4),"beta":F(1,2),"compute_unit_price":F(1,2000),
            "time_unit_price":F(1,1000),"external_mu":(F(1,2),F(1,2)),
            "policy_identity":policy_identity(choices),"policy_choices":dict(choices),
            "project_weights_modified":False}
