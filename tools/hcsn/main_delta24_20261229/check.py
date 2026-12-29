"""Independently bind all four additions and solve every published scalar query in high precision."""
import sys,json,math
from pathlib import Path
import mpmath as mp
from ..main_delta11_20261229.check import check
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
from ..main_delta22_20261229.check import DOC as PREV,REPLAY
from ..main_delta23_20261229.check import HEAD as BASE
HEAD="fb4bb534f9fbb6f133a0f092e74ce516e75b2cb7"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta24_20261229"
NDU="research/ndu_portfolio_continuation_20261229"
SPEECH=NDU+"/natural_inputs/speech_reconstruction"
IMAGE="research/cell_system_review_20261229/image_artifact_v2"

def manifest(root,items):
    check(len(items)==len({v["path"] for v in items}),"duplicate")
    for item in items:
        p=root/item["path"]
        check(identity(p)==item['sha256'] and p.stat().st_size==item['bytes'],item['path'])
    return len(items)

def verify_policy(root):
    p=root/REPLAY
    check(manifest(root,read(p/'ACTUAL_ARTIFACT_MANIFEST.json')['files'])==14,'replay files')
    res=p/'results_rog_v1'
    a,b=read(res/'REPLAY_QUALIFICATION.json'),read(PREV/'REPLAY.json')
    ta,tb=[q.pop('elapsed_seconds') for q in (a,b)]
    check(a==b and ta>0 and tb>0 and a['replayed_policies']==296 and a['training_steps']==0,'replayed')
    h=identity(res/'ACTUAL_FLOW_POLICY_REPLAY.npz')
    check(h==read(PREV/'PROCESS.json')['arrays'],'array identity')
    return dict(replayed=296,arrays=h,same_nontiming_fields=True,training=0)

def speech(root):
    p=root/SPEECH
    table=read(p/'PUBLICATION_GROUPS.json')
    groups=[f for g in table['groups'] for f in g['files']]
    check(manifest(p.parent,groups)==47 and not table['checkpoint_weights_included'],'speech sources')
    act=p/'actual_rog_v2'
    report=read(act/'INDEPENDENT_REVIEW.json')
    check(report['aggregate_sha256']==identity(act/'results/AGGREGATE.json') and
         report['passed'] and report['same_training_stream'] and report['all_14_input_sources_pinned']
         and report['original_cache_failure_preserved'],'review')
    z=report['baselines']['test'].copy()
    for key,arm in report['arms'].items():
        z.update({key+'.'+k:t for k,t in arm['test'].items()})
    scores={}
    for k,y in z.items():
        digits=list(y['per_digit'].values())
        check(len(digits)==10 and sum(d['valid_samples'] for d in digits)==y['valid_samples']==180493
              and sum(d['utterances'] for d in digits)==y['utterances']==64,k)
        val=math.fsum(d['mse']*d['valid_samples'] for d in digits)/180493
        check(math.isclose(val,y['mse'],rel_tol=1.e-12),'aggregate')
        scores[k]=val
    measure=scores['hcsn_state.normal']
    check(measure>scores['hcsn_state.cyclic_swapped_state'] and min(measure,scores['mlp.normal'])>
          max(scores['silence'],scores['training_mean_waveform']),'comparison')
    return dict(files=len(groups),public_policies=len(scores),items=64,samples=180493,mse=scores,
         private_checkpoints_loaded=False)

def solve(x):
    dt,rho,lam,beta,bound,_=map(mp.mpf,x['parameters'])
    values=list(map(mp.mpf,x['values']))
    p=[mp.mpf(n)/sum(x['counts']) for n in x['counts']]
    m=mp.fdot(values,p)
    v=mp.fdot([(t-m)**2 for t in values],p)
    g=mp.sqrt(1+v/dt)
    # Rationalized variance premium and safeguarded root; no initial guess from the tested implementation.
    target=m-beta*v/(g+1)+dt*mp.mpf(x['reward'])
    left,right=-bound,mp.mpf(0)
    def f(q):return q*(1+rho*dt)+lam*dt*mp.log(mp.cosh(q))-target
    check(f(left)<=0<=f(right),'bracket')
    z=target/(1+rho*dt)
    for _ in range(20):
        value=f(z)
        if abs(value)<mp.mpf('1e-46'):break
        if value<0:left=z
        else:right=z
        candidate=z-value/(1+rho*dt+lam*dt*mp.tanh(z))
        z=candidate if left<=candidate<=right else (left+right)/2
    check(abs(f(z))<mp.mpf('1e-45'),'precision')
    den=1+dt*(rho+lam*mp.tanh(z))
    return z,m,v,[q*(1-beta*(t-m)/g)/den for q,t in zip(p,values)],f

def rust(root):
    d=root/NDU/'rust_moment_ndu'
    record=read(d/'EXECUTION_SUMMARY.json')
    hist=read(d/'PUBLICATION_MANIFEST.json')
    check(manifest(root,hist['files'])==38 and record['tests']==dict(run=71,passed=71,skipped=0),'crates')
    path=d/'SOURCE_FREEZE_V2.json'
    check(identity(path)==hist['source_freeze_sha256']==record['source_freeze']['sha256'],'freeze')
    z=read(path)
    manifest(root,[dict(path=k,**v) for k,v in {**z['files'],**z['dependencies']}.items()])
    d=d/'results'
    req=read(d/'INPUTS.json')
    raw=[r.split() for r in (d/'RUST_OUTPUT.tsv').read_text().splitlines()]
    check(len(raw)==len(req['queries'])==832 and req['cases']==req['queries'][:256] and len(req['checks'])==192,'dimensions')
    errors=[]
    deriv=[]
    with mp.workdps(65):
        for i,(r,x) in enumerate(zip(raw,req['queries'],strict=True)):
            check(len(r)==8 and int(r[0])==i,'order')
            z,m,v,dy,f=solve(x)
            values=list(map(mp.mpf,r[1:4]))
            errors.append([float(abs(q-w)) for q,w in zip(values,(z,m,v))]+[float(abs(f(values[0])))])
            deriv.append(dy)
        slopes=[]
        for group in req['checks']:
            i=group['base_id']
            j,minus,plus=group['query_ids']
            dt,rho,lam=req['cases'][i]['parameters'][:3]
            change=float(raw[j][1])-float(raw[i][1])
            check(-2e-12<=change<=group['uplift']/(1+dt*(rho-lam))+2.e-12,'bounds')
            slope=(mp.mpf(raw[plus][1])-mp.mpf(raw[minus][1]))/(2*group['epsilon'])
            slopes.append(float(abs(slope-deriv[i][group['atom']])))
    maxima=list(map(max,zip(*errors)))
    check(max(maxima)<2e-12 and max(slopes)<2e-7,'accuracy')
    return dict(rows=len(raw),max_root_mean_variance_equation=maxima,derivatives=len(slopes),
                max_slope_error=max(slopes),digits=65,source_identities=10,reran_rust=False)

def run(root):
    n=inventory(root,read(DOC/'SOURCES.json'),BASE,HEAD,17,104)
    s=read(root/IMAGE/'SOURCE_FREEZE.json')['files']
    check(all(identity(root/k)==h for k,h in s.items()),'image identity')
    return dict(commit=HEAD,changes=104,bytes=n,policy=verify_policy(root),image_sources=len(s),
                speech=speech(root),moment=rust(root))

if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
