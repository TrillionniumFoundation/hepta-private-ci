"""Preserve original finished files; no new numerical/scientific execution."""
from pathlib import Path
from fractions import Fraction
import base64,hashlib,json,os,resource,time,zipfile

ROOT=Path('/home/qian-qi/wsp_ndu_risk_cap_20261222_a467_formal_v1')
EXPECTED='1647eb918e4a2c5a7e7943d9b58279226da265f0bc3d183063b1b4b09e46b07e'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    raw=(ROOT/'PROTOCOL.json').read_bytes();assert pin(raw)['sha256']==EXPECTED
    proto=json.loads(raw);epoch=json.loads((ROOT/'EPOCH_RESULT.json').read_bytes())
    assert epoch['all_completed'] and len(epoch['children'])==12
    for n,p in proto['files'].items():assert pin((ROOT/n).read_bytes())==p,n
    summaries=[]
    for child in sorted(epoch['children'],key=lambda x:x['id']):
        p=ROOT/'results'/child['id']/'RESULT.json';b=p.read_bytes()
        assert pin(b)['sha256']==child['result_sha256']
        r=json.loads(b);s=r['result'];assert r['completed'] and s['closed_to_declared_tolerance']
        parents={k:s['parent'][k] for k in ('mean','calls','completion')}
        cols=[]
        for col in s['best_columns']:
            cols.append({**{k:col[k] for k in ('mean','calls','completion')},
                         'root_actions':[p[0] for p in col['policies']],
                         'states_per_world':[len(p) for p in col['policies']]})
        summaries.append({'id':child['id'],'job':r['job'],'parent':parents,'metrics':r['best_metrics'],
            'lower':s['lower'],'upper':s['upper'],'gap':s['gap'],'columns':s['columns'],
            'complete_DPs':s['complete_DPs'],'exact_basis_systems':s['exact_basis_systems'],
            'knots':s['knots'],'excluded_thresholds':s['excluded_thresholds'],
            'open_phase_thresholds':s['open_phase_thresholds'],'mixture_coefficients':s['best']['coefficients'],
            'best_column_metrics':cols,'CPU_seconds':r['CPU_seconds'],'wall_seconds':r['wall_seconds'],
            'maxrss_kib':r['maxrss_kib'],'raw_result':pin(b)})
    summary={'epoch':epoch,'cases':summaries,'actual_new_worlds':0,'model_forwards':0,'gradient_steps':0,'weight_edits':0}
    summary_raw=(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode()
    folder=ROOT/'delivery_v1';folder.mkdir(exist_ok=False)
    (folder/'SUMMARY.json').write_bytes(summary_raw)
    members={n:(ROOT/n).read_bytes() for n in sorted(proto['files'])}
    for n in ('PROTOCOL.json','EPOCH_RESULT.json'):
        members[n]=(ROOT/n).read_bytes()
    for directory in ('results','launch_logs'):
        for p in sorted((ROOT/directory).rglob('*')):
            if p.is_file():members[str(p.relative_to(ROOT))]=p.read_bytes()
    members['SUMMARY.json']=summary_raw
    manifest={n:pin(b) for n,b in members.items()}
    members['MANIFEST.json']=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    assert len(members)<256 and sum(map(len,members.values()))<24<<20
    dest=folder/'Hepta_Neuron_Four_Constraint_NDU_20261222_a467.private.zip'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n,b in sorted(members.items()):
            i=zipfile.ZipInfo(n,date_time=(2026,12,22,0,0,0));i.external_attr=0o600<<16
            z.writestr(i,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    assert dest.stat().st_size<16<<20
    with zipfile.ZipFile(dest) as z:
        assert set(z.namelist())==set(members) and z.testzip() is None
        for n,b in members.items():assert z.read(n)==b,n
    data=dest.read_bytes();chunks=folder/'chunks';chunks.mkdir()
    for off in range(0,len(data),46080):
        (chunks/(str(off).zfill(10)+'.b64')).write_text(base64.b64encode(data[off:off+46080]).decode())
    result={'completed':True,'archive':str(dest),**pin(data),'files':len(members),'original_bytes':sum(map(len,members.values())),
            'all_original_member_bytes_verified':True,'summary':pin(summary_raw),'new_scientific_execution':0,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start}
    (folder/'PACKAGE_RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result),flush=True)
if __name__=='__main__':main()
