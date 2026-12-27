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
        'direct_a3_f32':'932b1783c795956621097a09a788be905522062d5b2371586381810e034eeac2',
        'matched_bp4_f32':'1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134'}
    preparation=r.json.loads((ROOT/'INPUT_PREPARATION.private.json').read_bytes())
    if preparation['history_count']!=3824 or preparation['new_casts'] or preparation['Actor'] or preparation['entropy']:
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
    r.save(ROOT/'ARMS_PREPARED.json',{'schema':'matched161-fixed-endpoint-four-arm-identity-v1','arms':arms,
        'nonnetwork_canonical_sha256':r.sha(body),'new_quantization_or_candidate_selection':False,
        'design_exposure':{'parent':'Inherited original checkpoint; this stage performs no fit.',
            'robust_f32':'Original shared parent plus robust margin repair on old33 only.',
            'direct_a3_f32':'Direct-edit A3 from frozen exposed161 scope; unique A3/B3 bytes; no further editing.',
            'matched_bp4_f32':'Genuine autograd BP4 from the same exposed161 scope; fixed final endpoint; no further training.'},
        'same_design_world_exposure_A3_BP4':True,'identical_training_paths_or_compute':False,'new_Actor_calls':0,'new_worlds':0,'new_entropy':0})
    rows=[r.json.loads(x) for x in (ROOT/'inputs/known_signatures.jsonl').read_bytes().splitlines()]
    binary=(ROOT/'inputs/known_sha256.bin').read_bytes()
    if len(rows)!=3824 or len(set(rows))!=3824 or binary!=b''.join(r.hashlib.sha256(x.encode()).digest() for x in rows):raise ValueError('full history bijection')
    records=[]
    for folder in ('inputs','provenance'):
        for p in sorted((ROOT/folder).rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:
                b=p.read_bytes();records.append({'path':str(p.relative_to(ROOT)),'bytes':len(b),'sha256':r.sha(b)})
    r.save(ROOT/'INPUT_MANIFEST.json',{'schema':'matched161-fixed-endpoint-challenge-inputs-v1','files':records,
        'all_known_signatures':3824,'input_bytes':sum(x['bytes'] for x in records),'private':True})
    profile=r.observe(r.np,r.scipy,r.RoundingGuard())
    r.save(ROOT/'NUMERIC_PROFILE_FROZEN.json',profile)
    print(r.json.dumps({'inputs':len(records),'input_bytes':sum(x['bytes'] for x in records),'arms':4,'history':3824,'Actor':0,'worlds':0,'entropy':0}))
if __name__=='__main__':main()
