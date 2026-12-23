"""Static affine MAC ledger from two exact sources; no model/data execution."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path

EXPECTED = {
    'neural_media_model.py':'54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c',
    'neural_media_tree.py':'ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179'}
MODES = ('text','image','audio','video')


def ledger(root):
    sources, bodies = {}, {}
    for name,expected in EXPECTED.items():
        raw = (root/name).read_bytes()
        observed = hashlib.sha256(raw).hexdigest()
        if observed != expected:
            raise ValueError('Exact frozen source identity required: '+name)
        sources[name] = dict(bytes=len(raw),sha256=observed)
        bodies[name] = raw
    # Parse literal declarations only; do not execute/import the producer module.
    literals = {}
    for node in ast.parse(bodies['neural_media_model.py']).body:
        if isinstance(node,ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0],ast.Name):
            key = node.targets[0].id
            if key in ('DIMENSIONS','PARAMETERS','SHAPES'):
                literals[key] = ast.literal_eval(node.value)
    dimensions = literals['DIMENSIONS']
    base_shapes = dict(literals['SHAPES'])
    if dimensions != (16448,3072,16000,12288) or literals['PARAMETERS'] != 827123:
        raise ValueError('Frozen parameter profile differs')
    heads = dict(zip(MODES,(16*d for d in dimensions)))
    adapter = math.prod(base_shapes['adapter_w'])
    policy = math.prod(base_shapes['policy_w'])
    advance = math.prod(base_shapes['flow1_w'])+math.prod(base_shapes['flow2_w'])
    parameters = sum(math.prod(v) for v in base_shapes.values())+sum(17*d for d in dimensions)
    if parameters != 827123 or (adapter,policy,advance) != (12288,110,1920):
        raise ValueError('Frozen affine declarations differ')
    # Tree control flow is manually source-reviewed and pinned above:
    # initial one head/mode; two first innovations/mode; 8 first branches
    # times two second innovations/mode -> 19 of each mode, 9 policies,8 advances.
    per_tree = adapter+19*sum(heads.values())+9*policy+8*advance
    root = adapter+sum(heads.values())+policy
    paths = [dict(actions=['STOP'],dense_affine_macs=root)]
    for first in MODES:
        first_cost = root+heads[first]+advance+policy
        paths.append(dict(actions=[first,'STOP'],dense_affine_macs=first_cost))
        for second in MODES:
            paths.append(dict(actions=[first,second],dense_affine_macs=first_cost+heads[second]))
    return dict(schema='natural-frozen-base-affine-mac-source-ledger-v1',
        source_files=sources,base_parameters=parameters,measured=False,
        counting_definition='One multiply-accumulate per dot-product weight element in the base adapter/linear heads/policy/advance; no hardware FLOP conversion.',
        component_macs=dict(adapter=adapter,heads=heads,all_initial_heads=sum(heads.values()),
                            policy=policy,advance=advance),
        full_enumerated_tree=dict(head_calls_by_mode=19,total_heads=76,policy_calls=9,
            advance_calls=8,initial_calls=1,dense_affine_macs=per_tree),
        full_eight_context_actual_batch_dense_affine_macs=8*per_tree,
        fixed_seven_actual_batches_dense_affine_macs=56*per_tree,
        adaptive_selected_path_assumptions='Root four drafts plus root policy; first refinement then shared advance and child policy; optional second refinement with no further policy/advance. These paths are analytical descriptions, not actual rollouts.',
        adaptive_paths=paths,
        maximum_adaptive_path_dense_affine_macs=max(p['dense_affine_macs'] for p in paths),
        excluded=['encoder inference','phase integration and casts','bias additions','tanh and softmax',
            'innovation transforms','mask operations','soft/actual feedback','codec emission and parsing',
            'quality and CE calculations','all backward/autograd/norm/optimizer work',
            'clone/checkpoint/provenance/hash/I/O','control overhead and actual elapsed time'],
        phase_initial_calls_per_tree=1,
        original_fee_or_frozen_protocol_modified=False,
        runtime_performance_or_all_cost_bound_claimed=False,
        source_only=True,model_or_data_imported=False)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source-root',type=Path,required=True)
    args = ap.parse_args()
    print(json.dumps(ledger(args.source_root),sort_keys=True,indent=2))
