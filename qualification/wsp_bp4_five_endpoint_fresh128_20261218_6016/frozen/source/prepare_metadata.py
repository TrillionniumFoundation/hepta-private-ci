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
        'matched_bp4_f32':'1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134',
        'new_direct_f32':'6c97919fcac25af82e61691c05e66ad2fa4dd101cedfcb6c63c0066a51ae9d95',
        'new_autograd_f32':'6641175e1ba2f967709db2db7ca8f0c0ea79f994bbafc133ba20f93d4fc9fefe'}
    preparation=r.json.loads((ROOT/'INPUT_PREPARATION.private.json').read_bytes())
    if preparation['history_count']!=3952 or preparation['new_casts'] or preparation['Actor'] or preparation['entropy']:
        raise ValueError('pure preparation only')
    for item in preparation['files']:
        b=(ROOT/item['path']).read_bytes()
        if len(b)!=item['bytes'] or r.sha(b)!=item['sha256']:raise ValueError('input before decoding')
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
    if r.sha(body)!='1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa':raise ValueError('same nonnetwork canonical template')
    r.save(ROOT/'ARMS_PREPARED.json',{'schema':'BP4-centered-five-frozen-endpoints-identity-v1','arms':arms,
        'nonnetwork_canonical_sha256':r.sha(body),'new_quantization_or_candidate_selection':False,
        'design_exposure':{'parent':'Inherited complete checkpoint; no fit in this stage.',
            'robust_f32':'Old33 robust margin repair, fixed original baseline.',
            'matched_bp4_f32':'Previously trained BP4; the common starting point for the new pair.',
            'new_direct_f32':'One BP4-centered Q147 direct endpoint; original planning gate false and design161 quality true. No gate revision.',
            'new_autograd_f32':'Matched BP4-centered Q147 step2048 endpoint; original planning and design161 quality true. No new training.'},
        'same_BP4_start_and_frozen_protected_problem':True,'identical_optimization_procedures_or_compute':False,
        'new_Actor_calls':0,'new_worlds':0,'new_entropy':0})
    rows=[r.json.loads(x) for x in (ROOT/'inputs/known_signatures.jsonl').read_bytes().splitlines()]
    binary=(ROOT/'inputs/known_sha256.bin').read_bytes()
    if len(rows)!=3952 or len(set(rows))!=3952 or binary!=b''.join(r.hashlib.sha256(x.encode()).digest() for x in rows):raise ValueError('full history bijection')
    records=[]
    for folder in ('inputs','provenance'):
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                b=p.read_bytes();records.append({'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':r.sha(b)})
    r.save(ROOT/'INPUT_MANIFEST.json',{'schema':'BP4-centered-five-endpoint-challenge-inputs-v1','files':records,
        'all_known_signatures':3952,'input_bytes':sum(x['bytes'] for x in records),'private':True})
    profile=r.observe(r.np,r.scipy,r.RoundingGuard())
    original=(ROOT/'provenance/ORIGINAL_NUMERIC_PROFILE.json').read_bytes()
    if r.sha(original)!='91eb9712cadea126f5b9446a63fb9a7f1f3d0f60fc6af54e481ea151d0c0df3a' or r.canonical(profile)!=r.canonical(r.json.loads(original)):
        raise RuntimeError('strict original Actor numeric identity required before entropy')
    r.save(ROOT/'NUMERIC_PROFILE_FROZEN.json',profile)
    print(r.json.dumps({'inputs':len(records),'input_bytes':sum(x['bytes'] for x in records),'arms':5,'history':3952,'Actor':0,'worlds':0,'entropy':0}))
if __name__=='__main__':main()
