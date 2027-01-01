"""Frozen finite arithmetic checks; no benchmark labels or parameter selection."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import time

from .model import FixedPointR128, Q, RUNTIME_ID, MODEL_ID, ARCHIVE_SHA, L1_BOUND, rational_bounds


STRINGS = ("+","-","+-","-+","++--","+--+++--")
LONG_PATTERN = "+++---+--++-"
LONG_STEPS = 4096


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def save(path, value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")


def fraction_matrix(model):
    matrix = tuple(tuple(F(float(x)) for x in row) for row in model.original.transition)
    emission = tuple(tuple(F(float(x)) for x in row) for row in model.original.emission)
    prior = tuple(F(float(x)) for x in model.original.reset)
    return matrix,emission,prior


def full_matrix_step(matrix, emission, old, cursor, observation):
    predicted = old if cursor == 0 else tuple(sum((entry*mass for entry,mass in zip(row,old)),F(0))
                                             for row in matrix)
    weighted = tuple(value*mass for value,mass in zip(emission[(observation+1)//2],predicted))
    evidence = sum(weighted,F(0))
    return tuple(value/evidence for value in weighted),evidence


def execute(weights, output):
    output.mkdir(parents=True,exist_ok=False)
    root=Path(__file__).resolve().parents[2]
    paths=list(Path(__file__).parent.glob("*.py"))+[Path(__file__).with_name("THEOREM_ZH.md"),
        root/"tools/hcsn/renewal_belief_20261231/model.py",root/"tools/hcsn/numeric_belief_20261231/model.py"]
    protocol=dict(schema="hepta.renewal-q61-mechanical-protocol.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        model_id=MODEL_ID,archive_sha256=ARCHIVE_SHA,runtime_id=RUNTIME_ID,bits=61,
        short_strings=STRINGS,exact_matrix_steps=sum(map(len,STRINGS)),
        long_pattern=LONG_PATTERN,long_steps=LONG_STEPS,
        source_hashes={str(p.relative_to(root)):sha(p.read_bytes()) for p in sorted(paths)},
        scientific_samples=0,native_calls=0,gradient_steps=0,optimizer_steps=0,
        modifies_frozen_confirmation=False,scope="R128 only, exact integer CPU reference and finite checks")
    save(output/"PROTOCOL.json",protocol)
    started=time.perf_counter()
    model=FixedPointR128(weights.read_bytes())
    matrix,emission,prior=fraction_matrix(model)
    # Check all stored columns and the exact diagonal-scaled cross-ratio bound.
    assert all(sum((row[v] for row in matrix),F(0)) == 1 for v in range(128))
    d=tuple(F(128*128,r)-127 for r in model.r)
    assert max(d)==16257 and d.count(max(d))>=2
    for u in range(128):
        for v in range(128):
            scaled=matrix[u][v]/(prior[u]*F(model.r[v],128))
            assert scaled==(d[v] if u==v else 1)
    assert F(16257-1,16257+1)==F(8128,8129)
    rows=[];maximum_l1=F(0)
    for text in STRINGS:
        state=model.initial();exact=prior
        for index,sign in enumerate(text):
            observation=1 if sign=="+" else -1
            before=state
            rounded_prior=tuple(F(q,sum(before.q)) for q in before.q)
            local,evidence=full_matrix_step(matrix,emission,rounded_prior,index,observation)
            exact,_=full_matrix_step(matrix,emission,exact,index,observation)
            state,actual_evidence,stats=model.step(observation,state)
            assert actual_evidence==evidence
            expected=tuple((Q*value.numerator)//value.denominator for value in local)
            assert state.q==expected and before.cursor==index
            actual=tuple(F(q,sum(state.q)) for q in state.q)
            error=sum((abs(x-y) for x,y in zip(actual,exact)),F(0))
            assert error<=L1_BOUND and min(actual)>0
            if index==0:assert error==0
            maximum_l1=max(maximum_l1,error)
            rows.append(dict(text=text,prefix=index+1,conditional_evidence=str(evidence),
                l1_error=str(error),l1_error_display=float(error),stats=stats,
                packed_q_sha256=sha(struct.pack("<128Q",*state.q))))
    state=model.initial();max_bits=0;min_mass=Q
    for index in range(LONG_STEPS):
        sign=LONG_PATTERN[index%len(LONG_PATTERN)]
        state,_,stats=model.step(1 if sign=="+" else -1,state)
        max_bits=max(max_bits,stats["maximum_numerator_bits"],stats["denominator_bits"])
        min_mass=min(min_mass,stats["minimum_q"])
    packed=struct.pack("<128Q",*state.q)
    (output/"long_q61.bin").write_bytes(packed)
    assert len(packed)==1024 and max_bits<=80
    invalid=(replace(model.initial(),q=(0,)+(Q//128,)*127),
        replace(model.initial(),cursor=True),replace(model.initial(),runtime_id="wrong"),
        replace(model.initial(),q=(Q//128+1,Q//128-1)+(Q//128,)*126))
    for value in invalid:
        try:model.validate(value)
        except ValueError:pass
        else:raise AssertionError("invalid state accepted")
    table=[{k:(str(v) if isinstance(v,F) else v) for k,v in rational_bounds(bits).items()}
           for bits in (30,48,61)]
    assert L1_BOUND<F(9,10**10)
    report=dict(schema="hepta.renewal-q61-mechanical-result.v1",status="passed",
        completed_utc=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.perf_counter()-started,
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),runtime_id=RUNTIME_ID,model_id=MODEL_ID,
        archived_weights_sha256=sha(weights.read_bytes()),all128_stored_columns_exact=True,
        all16384_scaled_entries_exact=True,cross_ratio_max=16257**2,contraction="8128/8129",
        exact_matrix_steps=len(rows),integer_reference_updates=len(rows)+LONG_STEPS,
        scientific_samples=0,new_hia_calls=0,gradient_steps=0,optimizer_steps=0,production_adoption=False,
        maximum_exact_oracle_l1=str(maximum_l1),maximum_exact_oracle_l1_display=float(maximum_l1),
        uniform_l1_upper=str(L1_BOUND),uniform_l1_upper_display=float(L1_BOUND),bounds=table,
        maximum_long_temporary_bits=max_bits,minimum_long_mass=min_mass,
        long_steps=LONG_STEPS,packed_mass_bytes=len(packed),packed_mass_sha256=sha(packed),
        invalid_states_rejected=len(invalid),qualifies_full_br_mixture=False,
        reads_scientific_panel=False,rows=rows)
    save(output/"RESULT.json",report)
    for p in paths:
        assert sha(p.read_bytes())==protocol["source_hashes"][str(p.relative_to(root))]
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--weights",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    execute(args.weights,args.output)
