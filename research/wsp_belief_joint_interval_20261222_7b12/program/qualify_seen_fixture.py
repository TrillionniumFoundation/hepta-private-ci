"""Integration qualification on a previously exposed archived world, never holdout."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from fresh_interfaces_4304 import load_interfaces
from experiment_base import (inputs,actor,physical_states,full_predictions,add_guards,empty_cost,canonical,identity)
from confirmation import json_value
import fresh512_core as core
from exact_budget import ExactBudget


def main():
    root = Path(__file__).resolve().parent
    model,bodies,known = inputs(root/'private_inputs')
    old_history = Path('/workspace/scratch/4c6751f6ca7f/private_inputs/known6032.jsonl').read_bytes()
    decoded = [json.loads(line) for line in old_history.splitlines()]
    reconstructed = b''.join(hashlib.sha256(text.encode()).digest() for text in decoded)
    assert reconstructed==(root/'private_inputs/history6032.sha256.bin').read_bytes()
    I = load_interfaces(np,root/'private_inputs/source_closure')
    fixture = Path('/workspace/scratch/0b80cd98f64f/hia_support_reachability_v2/inputs/world.json.gz')
    archived = json.loads(gzip.decompress(fixture.read_bytes()))
    public = archived['public']
    digest = hashlib.sha256(I.signature(public).encode()).digest()
    assert digest in known,'qualification fixture must already be excluded from new holdout'
    states,indices,masks = physical_states(I,public)
    cost = empty_cost()
    actors = {name:actor(I,model,body) for name,body in bodies.items()}
    predictions = full_predictions(actors,public,states,masks,cost)
    add_guards(predictions,masks,cost)
    laws = {}
    for name,source in [('learned',I.planning['OwnTableLaw'](actors['parent'],I.ctx)),('independent',I.ctx.law)]:
        raw = json_value(I.law_graph(I.ctx,public,states,indices,I.ctx.Oracle(public,source,actors['parent'].confusion)))
        work = ExactBudget(operations=20000000,cpu_seconds=60,wall_seconds=120)
        counts = core.initial_counts()
        parsed = core.parse_law(raw,states,masks,work,counts)
        baseline = core.complete_root(parsed,predictions['parent']['actions'].tobytes(),predictions['parent']['actions'].tobytes(),work,counts)
        guarded = core.complete_root(parsed,predictions['joint']['actions'].tobytes(),predictions['parent']['actions'].tobytes(),work,counts)
        assert all(baseline[k]==guarded[k] for k in ('calls','fees','completion'))
        laws[name] = {'root_PMFS_verified':2,'counts':counts,'exact':work.result()}
    result = {'role':'previously exposed fixture integration qualification, no new scientific world',
        'fixture':identity(fixture.read_bytes()),'history_mirror_reconstructed_from_original_jsonl':identity(reconstructed),
        'historical_jsonl':identity(old_history),'fixture_semantic_signature_is_already_in_history':True,
        'states':len(states),'laws':laws,'cost':cost,'passed':True}
    (root/'QUALIFICATION_SEEN.json').write_text(canonical(result)+'\n')
    print(json.dumps({'passed':True,'states':len(states),'history_count':len(known),'fresh_worlds':0,'entropy_calls':0}))


if __name__=='__main__':
    main()
