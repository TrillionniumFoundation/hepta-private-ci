"""Independent host reconciliation. Raw decisions remain in memory or in the private fixture."""
from pathlib import Path
import re,json,sys,hashlib,collections
STAGES=('ingest','interrupt','undo','read')
COUNTERS='frames touches fresh_frames new_layout occlusion wrong_shown save_denied retry saved rollback undo duplicate rejected_messages'.split()
def need(ok,why):
    if not ok:raise ValueError(why)
def digest(key,undo):
    rows=[]
    for i,m in enumerate(key['rows']):
        if m['decision']=='A':
            v,s=(2,'')if undo else (1,m['expect'])
            rows.append(f'{i}|{v}|{s}\n')
    return hashlib.sha256(''.join(rows).encode('ascii')).hexdigest()
def verify(key,records,android=True):
    expected=''.join(row['decision']for row in key['rows'])
    a=expected.count('A');n=len(expected)
    wanted=n-a
    count=4*a+2*sum(len(row['expect'])for row in key['rows']if row['decision']=='A')
    layout={'ingest':[count+6*a+wanted,count,count,count,a,a,a,a,a,0,0,0,wanted],
            'interrupt':[2*a+wanted,a,a,a,0,0,0,0,0,a,0,0,wanted],
            'undo':[4*a+wanted,2*a,2*a,2*a,0,0,0,0,0,0,a,a,wanted],
            'read':[n,0,0,0,0,0,0,0,0,0,0,0,wanted]}
    need(set(records)==set(STAGES),'stage set')
    detail={};clock=collections.Counter()
    for stage in STAGES:
        d=records[stage]
        need(d['phase']==stage and d['status']==('VERIFIED'if android else 'DESKTOP_AWT'),'status')
        for k in ['packet','order','decoded']:need(key[k]==d[k],k)
        need(d['verdicts']==expected,'unexpected decision')
        need(d['state']==digest(key,stage in ('undo','read')),'sqlite mismatch')
        if android:need(d['media']=='4_4_64_4_0_0_0_0','android decoder')
        else:need(d['video']=='4_64_4','desktop decoder')
        parts=[int(k)for k in d['counts'].split('_')]
        need(parts==layout[stage],'event accounting '+stage)
        totals=dict(zip(COUNTERS,parts))
        clock.update(totals)
        detail[stage]=dict(counts=totals,state_sha256=d['state'])
    return dict(profile='private-android-pixelcopy'if android else 'desktop-headless-awt',
        packet=key['packet'],order=key['order'],stages=detail,counts_all_stages=clock,
        messages_per_stage=n,admitted=a,rejected_cross_modal=expected.count('X'),
        rejected_commitment=expected.count('O'),independent_sqlite_hashes_match=True,
        observed_touches_equal_fresh_and_layout_changes=True)
def parse(log):
    need(re.search(r'(?m)^INSTRUMENTATION_CODE:\s*-1\s*$',log),'instrumentation failed')
    fields={}
    for k,v in re.findall(r'(?m)^INSTRUMENTATION_RESULT:\s*([a-z_]+)=([a-zA-Z0-9_]+)\s*$',log):
        need(k not in fields,'duplicate');fields[k]=v
    return fields
if __name__=='__main__':
    key=json.loads(Path(sys.argv[1]).read_bytes())
    if len(sys.argv)==3:
        d=json.loads(Path(sys.argv[2]).read_bytes())
    elif len(sys.argv)==6:d={name:parse(Path(f).read_text())for name,f in zip(STAGES,sys.argv[2:])}
    else:raise ValueError('blind.json plus one stage map JSON or four logs')
    print(json.dumps(verify(key,d),indent=1,sort_keys=True))
