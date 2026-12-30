#!/usr/bin/env python3
"""Drive the private synthetic fixture on ordinary disk under a new empty directory."""
from pathlib import Path
from contextlib import contextmanager
import json, os, tempfile, subprocess, time, selectors, sys, hashlib, statistics

HERE=Path(__file__).resolve().parent
BINARY=HERE/'target/release/examples/av_tail'
MONO=lambda:time.monotonic_ns()//1000
OPT='--opt-in-fixture'
def check(expr,detail):
    if not expr: raise AssertionError(detail)

def job(g=1,arm='cell',pitch=2,cap=2,age=0):
    return dict(generation=g,permutation=[(i+2*g)%7+1 for i in range(7)],subject=1,object=2,task=3,
                pitch=pitch,arm=arm,at=MONO()-age,max_attempts=cap)

@contextmanager
def private():
    with tempfile.TemporaryDirectory(dir=HERE,prefix='av-owner-') as tmp:
        yield Path(tmp)

def invoke(path,j,mode='run',flag='',wait=False,exe=BINARY,layout="append"):
    start=MONO()
    p=subprocess.Popen([exe,mode,str(start),flag,layout],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        cwd=path,env=dict(os.environ,TMPDIR=str(HERE)),text=True)
    data=json.dumps(j)
    try:
        if wait:
            p.stdin.write(data);p.stdin.close();p.stdin=None
            with selectors.DefaultSelector() as sel:
                sel.register(p.stdout,selectors.EVENT_READ)
                check(sel.select(50),'barrier wait timeout')
                line=p.stdout.readline()
            if line and 'barrier' in json.loads(line):
                mark=json.loads(line)
                check(mark['barrier']==mode,mark)
                return p,mark['observed']
            raise RuntimeError(line or p.stderr.read())
        out,err=p.communicate(data,timeout=50)
        check(out.strip() and p.returncode in [0,2] and not err, [p.returncode,out,err])
        v=json.loads(out)
        check(v['ok']==(p.returncode==0) and v['service_actions']==0,v)
        v['process_us']=MONO()-start
        if v.get('proposal'):
            v['source_to_observer_us']=MONO()-j['at']
            if v['source_to_observer_us']>=2_000_000:
                v['proposal']=None;v['ok']=False;v['error']='observer_late'
        return v
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=2)
        raise

def install(path,j):
    v=invoke(path,j,'install',OPT);check(v['ok'],v);return v

def stop(path,j,mode,race=False):
    p,mark=invoke(path,j,mode,wait=True)
    try:
        if race:
            v=invoke(path,j,'inspect')
            check(v.get('error')=='WriterUnavailable',v)
            mark['contender']=v['error']
    finally:
        p.kill();p.communicate(timeout=3)
        check(p.returncode==-9,p.returncode)
    return mark

def rejected(out,*errors):
    check(out.get('error') in errors and out.get('proposal') is None and out.get('calls',0)==0, out)
    return out['error']

def valid(result,j,audit,cost=63):
    check(result['ok'] and result['proposal']==j['permutation'][j['pitch']] and result['authority']=='deny_all',result)
    check(audit['ok'] and audit['state']=='Completed' and audit['typed'] and audit['calls']==0 and
          audit['lease']==1 and audit['usage']==cost and audit['quota']==j['max_attempts']*63 and
          audit[j['arm']+'_after']==result['after'] and audit['outstanding']==0,(result,audit))
    check(result['calls']==1 and audit['slots']==cost//63,(result,audit))
    check(result['source_to_observer_us']<2_000_000,result)


def fresh(path,j,phase,batch,cut='run',exe=BINARY,signal=None,layout='append'):
    # Both arms start the same setup and pipe protocol in a fresh private
    # directory. No pitch, clock of arrival or UI event is in the static plan.
    plan={k:v for k,v in j.items() if k not in ('pitch','at')}
    start=MONO()
    p=subprocess.Popen([exe,':'.join((phase,batch,cut)),str(start),OPT,layout],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,cwd=path,env=dict(os.environ,TMPDIR=str(HERE)),text=True)
    def message(data):
        p.stdin.write(json.dumps(data)+'\n');p.stdin.flush()
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ);check(sel.select(50),'timeout')
            line=p.stdout.readline();check(line,p.stderr.read() if not line else 'unexpected empty output')
        return json.loads(line)
    try:
        ready=message(plan)
        seen=MONO()
        check(ready['ready'],ready)
        j['at']=ready['at']
        check(j['at']==(start+ready['owner_setup_us'] if phase=='warm' else start),ready)
        if signal is not None:j['pitch']=signal()
        result=message(j['pitch'])
        end=MONO()
        r={'layout':layout,'installation':ready.get('installation'),'setup':ready.get('setup'),'ready_definition':ready.get('definition'),'phase':phase,'batch':batch,'arm':j['arm'],'generation':j['generation'],'pitch':j['pitch'],
           'expected':j['permutation'][j['pitch']],'setup_us':ready['owner_setup_us'],
           'setup_seen_us':seen-start,'arrival_to_read_us':end-j['at'],'total_to_read_us':end-start}
        if ready.get('definition') and 'definition' in result:
            check(ready['definition']==result['definition'],'changed definition')
        if 'barrier' in result:
            check(cut==result['barrier'],result)
            r['mark']=result['observed']
            p.kill();p.communicate(timeout=5);check(p.returncode==-9,p.returncode)
            return r
        out,err=p.communicate(timeout=5)
        check(not out and not err and p.returncode in (0,2) and result['service_actions']==0,(out,err,p.returncode,result))
        r['output']=result
        if result.get('proposal') is not None:
            result['source_to_observer_us']=r['arrival_to_read_us']
            if r['arrival_to_read_us']>=2_000_000:
                result['proposal']=None;result['ok']=False;result['error']='observer_late'
        if result.get('definition') is not None:
            r['audit']=a=invoke(path,j,'inspect',exe=exe,layout=layout)
            if result['ok']:valid(result,j,a)
            else:check(not result.get('proposal'),r)
        else:check(not result['ok'],r)
        return r
    except BaseException:
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)
        raise



def plan(arm):
    j=job(4,arm)
    del j['at'],j['pitch']
    return j

import concurrent.futures,threading,collections

def unit(k,kind,arm,phase,layout,barrier=None):
    with private() as path:
        j=plan(arm)
        if barrier:barrier.wait(timeout=20)
        begin=MONO()
        r=fresh(path,j,phase,'packed',signal=lambda:[4,1,6,0,3,5,2][k],layout=layout)
        end=MONO()
        r.update(kind=kind,index=k)
        sizes=r['setup']
        check((sizes['primary_file']['extent_bytes']==40)==(layout=='append'),r)
        check((sizes['witness_file']['extent_bytes']==112)==(layout=='append'),r)
        return r,begin,end

def trials():
    tasks=[];windows=[]
    arms=('cell','neuron')
    for k in range(7):
        layouts=('append','slots') if k%2==0 else ('slots','append')
        blocks=['single_cold','same_layout','single_warm','same_arm']
        blocks=blocks[k%4:]+blocks[:k%4]
        for block in blocks:
            if block.startswith('single'):
                for i,arm in enumerate(arms):
                    for layout in (layouts if i==0 else reversed(layouts)):
                        tasks.append(unit(k,'single',arm,block.split('_')[1],layout)[0])
            else:
                if block=='same_layout':
                    pairs=[[(arm,l) for arm in arms] for l in layouts]
                else:
                    pairs=[[(arm,l) for l in layouts] for arm in arms]
                for pair in pairs:
                    barrier=threading.Barrier(2)
                    with concurrent.futures.ThreadPoolExecutor(2) as workers:
                        futures=[workers.submit(unit,k,block,arm,'warm',l,barrier) for arm,l in pair]
                        both=[f.result() for f in futures]
                    tasks.extend(r for r,_,_ in both)
                    windows.append(dict(kind=block,index=k,roles=pair,
                       start_skew_us=max(a for _,a,_ in both)-min(a for _,a,_ in both),
                       overlap_us=max(0,min(b for _,_,b in both)-max(a for _,a,_ in both)),
                       pair_total_us=max(b for _,_,b in both)-min(a for _,a,_ in both)))
    check(len(tasks)==112 and len(windows)==28,'trial size')
    return tasks,windows

def distribution(v):
    return dict(n=len(v),minimum=min(v),median=statistics.median(v),maximum=max(v)) if v else dict(n=0)
def details(g):
    intervals=collections.defaultdict(list)
    for x in g:
        intervals['setup'].append(x['setup_seen_us'])
        intervals['arrival'].append(x['arrival_to_read_us'])
        intervals['full'].append(x['total_to_read_us'])
        if x['output']['ok']:intervals['accepted'].append(x['arrival_to_read_us'])
        t=x['output'].get('timing',{})
        bars=t.get('barriers_ns',[])
        for stage,row in zip(['grant','publish'],bars):
            pre,p_sync,w_all,w_sync,tot=row
            check(pre+p_sync+w_all==tot and w_sync<=w_all,row)
            for label,value in zip(['build_write','data_sync','witness','witness_sync','total'],row):
                intervals[stage+'_'+label].append(value/1000)
        if 'published_us' in t and 'lease_verified_us' in t:
            intervals['readback'].append(t['lease_verified_us']-t['published_us'])
        if len(bars)==2:
            intervals['two_barriers'].append(sum(v[-1] for v in bars)/1000)
            intervals['four_syncs'].append(sum(v[1]+v[3] for v in bars)/1000)
        if 'audit' in x:intervals['reopen'].append(x['audit']['process_us'])
    return dict(trials=len(g),forwards=sum(x['output'].get('calls',0) for x in g),accepted=sum(x['output']['ok'] for x in g),
       reasons=collections.Counter(x['output']['error'] for x in g if not x['output']['ok']),
       times={k:distribution(v) for k,v in intervals.items()})
def summarize(rows):
    out={};paired={}
    for name in ('single-cold','single-warm','same_layout-warm','same_arm-warm','all'):
        subset=[r for r in rows if name=='all' or name==r['kind']+'-'+r['phase']]
        for l in ('append','slots'):
            g=[r for r in subset if r['layout']==l];out[name+'-'+l]=details(g)
            out[name+'-'+l]['by_arm']={a:details([r for r in g if r['arm']==a]) for a in ('cell','neuron')}
        def key(r):return r['arm'],r['phase'],r['index'],r['kind']
        left={key(r):r for r in subset if r['layout']=='append'}
        right={key(r):r for r in subset if r['layout']=='slots'}
        check(left.keys()==right.keys() and len(left)*2==len(subset),name)
        deltas=collections.defaultdict(list);gain=loss=0
        for k,r in left.items():
            s=right[k]
            check(r['pitch']==s['pitch'] and s['installation']==r['installation'],'different input')
            gain+=int(s['output']['ok'] and not r['output']['ok'])
            loss+=int(not s['output']['ok'] and r['output']['ok'])
            for flag in ('total_to_read_us','arrival_to_read_us','setup_seen_us'):
                deltas[flag].append(s[flag]-r[flag])
            for stage,a,b in zip(('grant','publish'),r['output'].get('timing',{}).get('barriers_ns',[]),
                    s['output'].get('timing',{}).get('barriers_ns',[])):
                deltas[stage+'_sum_us'].append((b[-1]-a[-1])/1000)
        paired[name]=dict(gain=gain,loss=loss,deltas={k:{**distribution(v),'faster':sum(x<0 for x in v)} for k,v in deltas.items()})
    return out,paired

if __name__=='__main__':
    rows,windows=trials()
    grouped,difference=summarize(rows)
    print(json.dumps(dict(rows=rows,windows=windows,grouped=grouped,paired=difference,
          sha256=hashlib.sha256(BINARY.read_bytes()).hexdigest()),sort_keys=True,indent=2))
