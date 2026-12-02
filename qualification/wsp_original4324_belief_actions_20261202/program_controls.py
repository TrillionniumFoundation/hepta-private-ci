"""Synthetic construction, exact endpoint, patch isolation, and coupled-DP controls."""
from fractions import Fraction as F
import copy
import json
from pathlib import Path
import tempfile
import numpy as np
import inputs as inp
import lp_program as lp
import parameter_gates as pg
import value_audit as audit


def must_reject(operation):
    try:
        operation()
    except AssertionError:
        return
    raise AssertionError("invalid synthetic endpoint accepted")


def main():
    with tempfile.TemporaryDirectory(prefix="hepta-b49-synthetic-") as directory:
        out = Path(directory)
        hidden = np.zeros((4,49),dtype="<f8")
        hidden[:,48] = 1
        hidden[:,0] = (1,-1,0.5,-0.5)
        scores = np.asarray([[0,.25,-1,-1,-.1,.1],[0,1.5,-1,-1,0,0],
            [0,-1,-1,-1,.2,-.2],[0,.5,-1,-1,-.75,.75]],dtype="<f8")
        data = {"hidden":hidden,"scores":scores,"legal":np.ones((4,6),dtype=np.bool_),
            "old_actions":np.asarray([1,1,4,5]),"targets":np.asarray([1,1,5,4])}
        matrix,rhs,objective,bounds,state,kind,sign,summary = lp.construct(data,np.zeros(49),out,lambda:None)
        assert matrix.shape == (102,98) and summary["unrestricted_q_ge_one"] == 1
        expected = np.zeros((4,98))
        expected[:,:49] = np.stack([hidden[0],-hidden[0],-hidden[2],hidden[3]])
        assert np.array_equal(matrix[:4].toarray(),expected)
        assert list(rhs[:2]) == [rhs[0],rhs[0]] and rhs[0] > 0 and all(rhs[i] < 0 for i in (2,3))
        assert np.array_equal(objective,np.r_[np.zeros(49),np.ones(49)])
        assert bounds[:49] == [(-8.0,8.0)]*49
        exact = lp.exact_residuals(data,np.zeros(98),rhs,state,kind,sign,np.zeros(49),out,lambda:None)
        assert exact["action_row_violations"] == exact["all_row_violations"] == 2
        assert exact["rows_exactly_audited"] == 102 and not exact["exact_inner_feasibility"]
        network = {"w1":[[0.0]*85 for _ in range(48)],"b1":[0.0]*48,
            "w2":[[0.0]*48 for _ in range(4)],"b2":[0.0]*4}
        network["w2"][3][0] = .25
        original = {"network":network,"physical_sentinel":{"preserved":True}}
        candidate = copy.deepcopy(original)
        candidate["network"]["w2"][3][0] = .75
        candidate["network"]["b2"][3] = -.125
        before,after,changed,report = pg.verify(original,candidate)
        assert list(changed) == [4272,4323]
        assert F(report["joint_squared_exact"]) == F(17,64)
        invalid = copy.deepcopy(candidate)
        invalid["network"]["w2"][0][0] = .1
        must_reject(lambda:pg.verify(original,invalid))
        invalid = copy.deepcopy(candidate)
        invalid["network"]["b2"][3] = 8.000000000000002
        must_reject(lambda:pg.verify(original,invalid))
        proposed = after[pg.INDICES].copy()
        materialized,_ = pg.materialize({"checkpoint":original},proposed,out)
        assert materialized == report
        with np.load(out / "PARAMETER_WORDS.private.npz",allow_pickle=False) as z:
            assert z["original"].tobytes() == z["inverse"].tobytes()
            assert z["candidate"][pg.INDICES].tobytes() == proposed.tobytes()
        rows = [{"state":{"tick":0},"baseline_action":1,"candidate_action":1},
                {"state":{"tick":1},"baseline_action":4,"candidate_action":5}]
        posterior = [(F(3,4),F(3,4))]*2
        branches = [[[(1,(F(1),F(1)),F(0))],[],[]],[[],[],[]]]
        old,new,delta,old_visits,new_visits,ledger = audit.full_values(rows,posterior,branches,lambda:None)
        assert old == [(F(-1,2),F(-1,2))]*2 and new == [(F(1,2),F(1,2))]*2
        assert delta == [(F(1),F(1))]*2 and old_visits == new_visits == [(F(2),F(2)),(F(1),F(1))]
    print(json.dumps({"schema":"hepta.b49.program-controls.v1","synthetic_action_rows":4,
        "unrestricted_continuation_case":True,"known_exact_inner_violation_retained":True,
        "two_immutable_or_box_rejections":True,"patch_and_inverse_words":True,
        "independent_coupled_delta_terminal_swap":True,"model_calls":0,"solver_calls":0,
        "private_inputs":0,"pass":True},indent=2))


if __name__ == "__main__":
    main()
