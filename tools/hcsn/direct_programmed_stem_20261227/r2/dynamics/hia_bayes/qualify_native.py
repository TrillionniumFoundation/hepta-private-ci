"""Held-out real-native feedback qualification against integer and FP64 references."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import time

import numpy as np

from .. import core
from .native_bayes import NativeBayes, MODEL, PROTECTED, SCALE


def integer_reference(weights, ready, action, observation):
    """Rational joint mass, round-half-up, and rational conditional mass."""
    row = weights[action][observation]
    prior = (Fraction(SCALE-ready, SCALE), Fraction(ready, SCALE))
    masses = [sum(prior[i]*row[i][j] for i in (0, 1)) for j in (0, 1)]
    joint = [math.floor(v+Fraction(1, 2)) for v in masses]
    return math.floor(Fraction(joint[1]*SCALE, joint[0]+joint[1])+Fraction(1, 2))


def qualify(bundle, skill_dir, output, binding_sha256):
    bundle, output = Path(bundle), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    binding = json.loads((bundle / "binding.json").read_text())
    profile = json.loads((bundle / "profile.json").read_text())
    bounds = json.loads((bundle / "source_bounds.json").read_text())
    workload = json.loads((bundle / "workload.json").read_text())
    skill = core.load_skill(skill_dir)
    assert skill.model_digest == MODEL and skill.protected_digest == PROTECTED
    weights = profile["event_weights_q24"]
    assert np.array(weights).shape == (2, 2, 2, 2)
    native = NativeBayes(bundle, binding_sha256)
    tolerance = bounds["local_absolute_probability_error_bound"]+1e-14
    protocol = dict(schema="hcsn.hia.bayes-q24.native-feedback-protocol.v1", binding_sha256=binding_sha256,
                    qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    native_loader_sha256=hashlib.sha256(Path(__file__).with_name("native_bayes.py").read_bytes()).hexdigest(),
                    model_digest=MODEL, profile_sha256=binding["files"]["profile.json"],
                    episode_priors=[0, 1, 7, SCALE//5, SCALE//2+3, SCALE-7, SCALE-1, SCALE],
                    schedules=["bursts", "alternating", "H3_action_feedback"], steps_per_episode=128,
                    integer_tolerance=0, one_step_fp64_tolerance=tolerance,
                    feedback_tolerance=None, feedback_error_is_measured_not_universally_bounded=True,
                    parameters_fitted=False, native_feedback_uses_actual_previous_native_output=True,
                    invalid_native_calls="run in HIA evaluation isolation; Python wrapper tests below do not execute invalid ABI calls",
                    production_adoption=False)
    (output/"PROTOCOL.json").write_text(json.dumps(protocol, indent=2, allow_nan=False)+"\n")
    rows=[]
    for case in workload["cases"]:
        if case["expected"]["status"] != "returned":
            continue
        r, a, o = case["arguments"]
        actual = native.update(r, a, o)
        reference = integer_reference(weights, r, a, o)
        assert actual == reference == case["expected"]["values"][0]
        p = np.array([1-r/SCALE, r/SCALE]) @ skill.event_weights[a, o]
        fp64 = float(p[1]/p.sum())
        error = abs(actual/SCALE-fp64)
        assert error <= tolerance
        rows.append(dict(arguments=[r,a,o], native_q24=actual, oracle_q24=reference,
                         fp64_probability=fp64, probability_error=error))
    episodes=[]
    for initial in protocol["episode_priors"]:
        for schedule in protocol["schedules"]:
            native_ready = oracle_ready = initial
            fp64_session = core.start_session(skill, prior_ready=initial/SCALE, scope="native-feedback")
            trajectory=[]
            for t in range(protocol["steps_per_episode"]):
                if schedule == "bursts":
                    a = int((t//7)%4 == 3)
                    o = int((t//13)%3 == 2)
                elif schedule == "alternating":
                    a = t%2
                    o = ((t//11)+int(t%7 == 0))%2
                else:
                    decision = core.start_session(skill, prior_ready=native_ready/SCALE, scope="native-action-readout").decide()
                    a = ("hold", "emit").index(decision["action"])
                    o = (t ^ (t>>1) ^ (t>>3)) & 1
                before = native_ready
                native_ready = native.update(native_ready, a, o)
                oracle_ready = integer_reference(weights, oracle_ready, a, o)
                assert native_ready == oracle_ready
                fp64_session.observe(("hold", "emit")[a], ("quiet", "active")[o])
                fp64 = fp64_session.posterior[1]
                local_joint = np.array([1-before/SCALE, before/SCALE]) @ skill.event_weights[a, o]
                local_reference = float(local_joint[1]/local_joint.sum())
                local_error = abs(native_ready/SCALE-local_reference)
                assert local_error <= tolerance
                trajectory.append(dict(step=t, action=a, observation=o, input_q24=before,
                                       native_q24=native_ready, oracle_q24=oracle_ready,
                                       fp64_probability=fp64, accumulated_error=abs(native_ready/SCALE-fp64),
                                       local_error=local_error))
            episodes.append(dict(initial_q24=initial,schedule=schedule,trajectory=trajectory,
                                 max_accumulated_error=max(x["accumulated_error"] for x in trajectory)))
    rejected=[]
    bad=[(True,0,0),(1.0,0,0),(float("nan"),0,0),(float("inf"),0,0),(-1,0,0),
         (SCALE+1,0,0),(0,True,0),(0,2,0),(0,0,False),(0,0,2),(0,"hold",0)]
    for i,args in enumerate(bad):
        try:
            native.update(*args)
        except ValueError:
            rejected.append(i)
        else:
            raise AssertionError("invalid wrapper input accepted")
    # Loaded native bytes remain immutable and stable even if a copied source file changes.
    with tempfile.TemporaryDirectory(dir=output) as temp:
        temp = Path(temp)
        for name in ("binding.json", "profile.json", "bayes.hiaasm", "bayes.so"):
            shutil.copyfile(bundle/name,temp/name)
        copied = NativeBayes(temp,binding_sha256)
        expected = copied.update(SCALE//2,0,1)
        try:
            os.write(copied._fd,b"x")
        except OSError:
            sealed_write_rejected=True
        else:
            raise AssertionError("sealed native memfd was mutable")
        with (temp/"bayes.so").open("ab") as f:
            f.write(b"tampered")
        assert copied.update(SCALE//2,0,1)==expected
        try:
            NativeBayes(temp,binding_sha256)
        except ValueError:
            tampered_reload_rejected=True
        else:
            raise AssertionError("tampered native file reloaded")
    try:
        NativeBayes(bundle,"0"*64)
    except ValueError:
        wrong_binding_rejected=True
    else:
        raise AssertionError("wrong binding accepted")
    result=dict(schema="hcsn.hia.bayes-q24.native-feedback-result.v1",passed=True,
                binding_sha256=binding_sha256,model_digest=MODEL,protected_digest=PROTECTED,
                one_step_cases=len(rows),one_step_max_error=max(x["probability_error"] for x in rows),
                episode_count=len(episodes),native_feedback_steps=sum(len(e["trajectory"]) for e in episodes),
                integer_mismatches=0,maximum_accumulated_probability_error=max(e["max_accumulated_error"] for e in episodes),
                wrapper_invalid_rejections=len(rejected),sealed_write_rejected=sealed_write_rejected,
                tampered_reload_rejected=tampered_reload_rejected,wrong_binding_rejected=wrong_binding_rejected,
                native_bytes_from_hia_tool=True,native_state_update_performed_in_python=False,
                action_feedback_policy="existing CPU-authored H3 alpha tree readout; native only Bayes state update",
                elapsed_seconds=time.monotonic()-started,production_adoption=False,
                all_input_source_bound=bounds,one_step_results=rows,episodes=episodes)
    (output/"QUALIFICATION.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    summary={k:v for k,v in result.items() if k not in ("episodes","one_step_results")}
    (output/"SUMMARY.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
    print(json.dumps(summary,indent=2,allow_nan=False))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle",required=True)
    parser.add_argument("--skill",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--binding-sha256",required=True)
    args=parser.parse_args()
    qualify(args.bundle,args.skill,args.output,args.binding_sha256)
