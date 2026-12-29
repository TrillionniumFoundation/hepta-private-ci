"""Read two physical summaries, bind the new invocation journal to the new one."""
import json,hashlib,subprocess,sys
from pathlib import Path
D=Path(__file__).resolve().parent
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads((D/p).read_bytes())
def matrix():
    a=read('earlier.json')
    b=read('physical.json')
    need(sha((D/'earlier.json').read_bytes())=='ded246c8fafb90e3643821f226df4295a797ed91d31389dc5d14a03fe168bada','predecessor')
    need(sha((D/'physical.json').read_bytes())=='db72db8ab44234ff9bcdac933792b8da0bc8fb37fce0fbf7797c80e719bef213','candidate')
    stages=[json.loads(l)for l in (D/'ledger.jsonl').read_bytes().splitlines()]
    need(len(stages)==3 and len(b['phases'])==3,'phases')
    for row,mode in zip(stages,['check','build','tests'],strict=True):
        cmd=['cargo','test'if mode=='tests'else mode,'--offline','--locked','--all-features','--workspace','--manifest-path','trillionnium/Cargo.toml']
        if mode=='check':cmd.append('--all-targets')
        if mode=='tests':cmd.append('--no-run')
        cmd.append('--message-format=json-render-diagnostics')
        phase=b['phases'][mode]
        need(row['command']==cmd and row['phase']==mode and row['rc']==0 and row['last']=={'reason':'build-finished','success':True},mode)
        need(row['count']==phase['messages'] and row['records']==phase['log_sha256'],'messages')
    def indexed(t):
        ids={tuple(k['target']):k for k in t['harness'].values()}
        need(len(ids)==len(t['harness'])==389 and sum(x['bytes'] for x in ids.values())==t['harness_bytes'],'artifact count')
        return ids
    x,y=indexed(a),indexed(b)
    need(x.keys()==y.keys(),'target triples')
    equal=[k for k in x if x[k]['sha256']==y[k]['sha256']]
    sized=[k for k in x if x[k]['bytes']!=y[k]['bytes']]
    need(not set(equal).intersection(sized),'material')
    evidence=read('observations.json')
    for k,tag in enumerate(['s106all96','s125physical','s130release96']):
        j=evidence[k]
        need(j['tag']==tag and j['exit']==0 and j['state']=='succeeded','dispatch')
        if k<2:need('complete '+b['tree'] in j['lines'][-1],'closing source tree')
    calls=read('calls.json')
    need(sum(k.endswith('.log')for k in calls)==30,'30 binary calls')
    for label in ('core','more','outputs','again'):
        h=sha((D/(label+'.log')).read_bytes())
        need(any(row.startswith('end '+label+' 0 '+h)for row in evidence[1]['lines']),'cross-check '+label)
    need((D/'outputs.log').read_bytes()==(D/'again.log').read_bytes(),'independent physical reads')
    result=subprocess.check_output([sys.executable,'-IBO',str(D/'replay.py')],cwd=D).decode()
    need(result.endswith('PASS '+b['commit']+' 389 14\n'),'case replay')
    return dict(before=a['commit'],after=b['commit'],target_triples=len(x),identical_bytes=len(equal),
        changed_digest=len(x)-len(equal),changed_size=len(sized),size_delta=b['harness_bytes']-a['harness_bytes'],
        invocations=30,roster_calls=16,executed=14,other_build_results_inherited=0,production_activation=False)
if __name__=='__main__':print(json.dumps(matrix(),sort_keys=True,indent=2))
