"""Immutable prior qualifications; reading them does not replay their computation."""
import hashlib
import json
from pathlib import Path

PINS = {
    "implicit.QUALIFICATION.json": [
        191377,
        "b580de4e265756a287c263e58bf8a8599ccf1e3bb7c4550acae0c0e8e5d1c3b4"
    ],
    "implicit.RUN_RECEIPT.json": [
        7245,
        "c3571021019a4d99f84dcf6e011f45f1df64c49692f4ec746e752209a675bb0b"
    ],
    "content.QUALIFICATION.json": [
        67358,
        "f353c465399270c6466348a18eb3d23d6b2f5fd6516d7ffd5155e5ffc49c5dc9"
    ],
    "content.RUN_RECEIPT.json": [
        21190,
        "a7d8f4e98ad393cfa5c55276eb7eadaf9c7ab4aa9aeb46080a294bd6121e9d13"
    ],
    "tensor.REVIEW.json": [
        288539,
        "8287be695944970d501e69701384667410c8d5679c266d4806d799251d4ae9e2"
    ],
    "tensor.RUN_RECEIPT.json": [
        2537,
        "07b91e18d46f949ccf449f923852e5c4710d144778ad513ef20c2dff4b6f89a9"
    ]
}

def verify_dependencies(directory, expected_sha256):
    root=Path(directory);path=root/'ACTUAL_DEPENDENCIES_V1.json'
    if path.is_symlink() or path.stat().st_size>65536:raise ValueError('bounded actual dependency manifest')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('actual dependency identity')
    manifest=json.loads(raw)
    if manifest['schema']!='hepta.persistent-context-actual-dependencies.v1':raise ValueError('dependency schema')
    records=manifest['files']
    if len(records)!=len(PINS) or {r['relative_path'] for r in records}!=set(PINS):raise ValueError('exact six prior artifacts')
    documents={};observed={}
    for row in records:
        name=row['relative_path'];expected=PINS[name];p=root/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=expected[0]:raise ValueError('prior artifact file')
        b=p.read_bytes();actual=[len(b),hashlib.sha256(b).hexdigest()]
        if actual!=expected or actual!=[row['bytes'],row['sha256']]:raise ValueError('prior artifact changed')
        documents[name]=json.loads(b);observed[name]=dict(bytes=len(b),sha256=actual[1])
    implicit=documents['implicit.QUALIFICATION.json'];content=documents['content.QUALIFICATION.json']
    audit=documents['tensor.REVIEW.json']
    if (not implicit['passed'] or implicit['schema']!='hepta.ndu-implicit-autograd-qualification.v3'
        or [implicit[k] for k in ('gradient_components_compared','independent_reference_roots','negative_cases_passed')]!=[172,366,10]):
        raise ValueError('qualified implicit prerequisite')
    if (not content['passed'] or content['model_forwards']!=28 or content['implicit_backward_calls']!=2
        or content['training_updates']!=0 or len(content['private_tensor_files'])!=38):
        raise ValueError('qualified original content prerequisite')
    if not audit['passed'] or audit['checks']!=3331 or any(audit[k] for k in ('new_model_calls','new_implicit_root_calls','new_backwards')):
        raise ValueError('saved Tensor independent review prerequisite')
    for prefix in ('implicit','content'):
        r=documents[prefix+'.RUN_RECEIPT.json']
        if not r['passed'] or r['scientific_execution_attempts']!=1 or not r['whole_tree_quiescent_before_artifact_io']:
            raise ValueError('prior actual run completion')
    r=documents['tensor.RUN_RECEIPT.json']
    if not r['passed'] or r['reader_attempts']!=1 or r['exit_code']!=0:raise ValueError('prior read-only completion')
    return dict(identities=observed,input_manifest_sha256=content['input_manifest_sha256'],
                previous_conditions_are_not_current_context_qualification=True)
