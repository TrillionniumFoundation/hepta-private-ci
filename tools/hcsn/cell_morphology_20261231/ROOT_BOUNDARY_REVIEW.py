"""Independent cross-radius review of morphology equations (5) and (6).
Does not change or rerun the frozen Colab qualification panel.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import sys

sys.dont_write_bytecode = True
from morphology_bounds import Boundary, GainBound, GainMode, Migration, Phase, check_piecewise

def bound(radius):
    return GainBound((1,), (GainMode(((F(1, 2),),), (radius/2,)),),
                     F(1, 2), max_delay=0, sweep_steps=1)

def branch(radius, expected_excess, expected_exit, expected_forcing):
    old = Phase(bound(F(2)), ((F(3),),),
                ((0, (0,), ((0,),), (F(5, 2),)),), 0, 10)
    incoming = F(21, 4)
    actual_next = incoming/2 + radius/2
    nxt = Phase(bound(radius), ((incoming,),),
                ((0, (0,), ((0,),), (actual_next,)),), 1, 11)
    move = Migration((1,), (1,), ((2,),), (F(1, 4),),
                     old_delay=0, new_delay=0, old_epoch=0, new_epoch=1,
                     old_fence=10, new_fence=11)
    report = check_piecewise((old, nxt), (Boundary(move),))
    first, second = report["phases"]
    assert first["exit_history_bound"] == "5/2"
    assert first["next_initial_bound"] == "21/4"
    assert second["incoming_bound"] == "21/4"
    assert F(second["initial_excess_observed"]) == expected_excess
    assert F(second["exit_history_bound"]) == expected_exit
    assert F(first["excess_forcing"]) == expected_forcing
    # Independent exact hand calculation, not the implementation's helper.
    exact_next_excess = max(F(0), F(2)*F(1, 2)*F(1)+F(2)*F(2)+F(1, 4)-radius)
    affine_excess = F(1)*F(1)+max(F(0), F(2)*F(2)+F(1, 4)-radius)
    assert exact_next_excess == expected_excess
    assert exact_next_excess <= affine_excess
    assert radius+F(1, 2)*exact_next_excess == expected_exit
    return {"next_radius":str(radius), "next_excess":str(expected_excess),
            "positive_part_affine_bound":str(affine_excess),
            "forcing_d":str(expected_forcing), "actual_next":str(actual_next),
            "next_step_envelope":str(expected_exit), "composition":report}

def main():
    here = Path(__file__).resolve().parent
    runner = here/"qualify_colab_v2.py"
    digest = hashlib.sha256(runner.read_bytes()).hexdigest()
    assert digest == "f587733d50efd88c8816fc3dda48abeb6d56945c3a43be668cb7229576e5109d"
    report = {
        "schema":"hepta.cell.morphology.root-boundary-review.v1",
        "status":"passed", "scope":"two independent cross-radius exact examples",
        "cases":[branch(F(10), F(0), F(10), F(0)),
                 branch(F(1), F(17, 4), F(25, 8), F(13, 4))],
        "frozen_colab_v2_sha256":digest,
        "comparison_only":True, "agentd_qualified":False,
    }
    output = Path(sys.argv[1]) if len(sys.argv)==2 else Path("ROOT_BOUNDARY_REVIEW.json")
    output.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({"status":"passed","cases":2,"output":str(output),"v2_sha256":digest}))

if __name__ == "__main__":
    main()
