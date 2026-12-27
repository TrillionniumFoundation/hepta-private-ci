"""Bind fixed byte copies and numerical environment; zero real Actor/world draws."""
from pathlib import Path
import os,sys
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'inputs/vendor'))
import run_fresh128 as r

def main():
    if any((ROOT/x).exists() for x in ('run','LAUNCH_INTENT.private.json','SCIENTIFIC_RUN_CLAIM.private.json')):raise ValueError('preparation only before science')
    hashes={
        'parent':'f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa',
        'robust_f32':'4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429',
        'raw_autograd_f32':'837d63fa39cc60091779e6bfc794b274bbc676df0e9cf8e1ac29958fa655ff25',
        'reachable_repair_f32':'932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2'}
    template=r.json.loads(r.gzip.decompress((ROOT/'inputs/parent_template.private.json.gz').read_bytes()))
    arms={};body=None
    for name,pin in hashes.items():
        path=ROOT/'inputs/models'/(name+'.safetensors');raw=path.read_bytes()
        model=r.from_safetensors(template,path,pin)
        physical=r.canonical({k:v for k,v in model.items() if k!='network'})
        if body is None:body=physical
        if physical!=body:raise ValueError('shared nonnetwork body')
        arms[name]={'path':str(path.relative_to(ROOT)),'bytes':len(raw),'sha256':pin,
            'canonical_sha256':r.sha(r.canonical(model)),'tensors':4,'words':4324,
            'storage':'F32','execution':'unchanged original FP64 Actor'}
    r.save(ROOT/'ARMS_PREPARED.json',{'schema':'fixed-endpoint-four-arm-identity-v1','arms':arms,
        'nonnetwork_canonical_sha256':r.sha(body),'new_quantization_or_candidate_selection':False,
        'design_exposure':{'parent':'Inherited original checkpoint; this stage performs no fit.',
            'robust_f32':'Original shared parent plus robust margin repair on old33 only.',
            'raw_autograd_f32':'Original shared parent/body intervention plus 196-head BP on old33 only; fixed final step; prior complete F32 cast.',
            'reachable_repair_f32':'Additional exposed161 repair: old33 plus the previous prospective128; unique A3/B3 bytes.'},
        'matched_data_edit_vs_training_comparison':False,'new_Actor_calls':0,'new_worlds':0,'new_entropy':0})
    rows=[r.json.loads(x) for x in (ROOT/'inputs/known_signatures.jsonl').read_bytes().splitlines()]
    binary=(ROOT/'inputs/known_sha256.bin').read_bytes()
    if len(rows)!=3696 or len(set(rows))!=3696 or binary!=b''.join(r.hashlib.sha256(x.encode()).digest() for x in rows):raise ValueError('full history bijection')
    records=[]
    for folder in ('inputs','provenance'):
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                b=p.read_bytes();records.append({'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':r.sha(b)})
    r.save(ROOT/'INPUT_MANIFEST.json',{'schema':'fixed-endpoint-challenge-inputs-v1','files':records,
        'all_known_signatures':3696,'input_bytes':sum(x['bytes'] for x in records),'private':True})
    profile=r.observe(r.np,r.scipy,r.RoundingGuard())
    r.save(ROOT/'NUMERIC_PROFILE_FROZEN.json',profile)
    print(r.json.dumps({'inputs':len(records),'input_bytes':sum(x['bytes'] for x in records),'arms':4,'history':3696,'Actor':0,'worlds':0,'entropy':0}))
if __name__=='__main__':main()
