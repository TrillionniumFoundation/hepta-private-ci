"""Validate the minimal public API projection and reproduce both fixed sampling stages."""
import hashlib,json,sys,re
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TABLE=ROOT.with_name('causal_blind_grid_20261229')
TARGET=ROOT.with_name('causal_blind_targets_20261229')
A,B,C,D=(f'2026-{d}T00:00:00Z' for d in ('11-01','12-01','12-28','12-29'))


def check(ok,note):
    if not ok: raise ValueError(note)


def stamp(t):
    if type(t)!=str or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',t):return False
    try:datetime.strptime(t,'%Y-%m-%dT%H:%M:%SZ')
    except ValueError:return False
    return True


def pos(x):
    return type(x)==int and x>0


def read(folder,period):
    data=[]
    for start in (1,13,25,37):
        got=json.loads((folder/('%s_%02d.json'%(period,start))).read_bytes())
        check([r['order'] for r in got]==list(range(start,start+12)),'fixed order')
        data.extend(got)
    return data


def unpack(pack,start,end,all_ids):
    attempts=pack['trials']
    check(1<=len(attempts)<=3,'trial count')
    check([t['n'] for t in attempts]==[20,10,5][:len(attempts)],'page sizes')
    check(all(t['reason']=='size' for t in attempts[:-1]),'restart')
    t=attempts[-1]
    if pack['state']=='unknown':
        check(t['reason'] in ('run_id','pagination','shape','scope','transport','size') and 'rows' not in pack,'unknown')
        return None
    check(pack['state']=='ok' and t['reason']==None,'terminal')
    rows,total,n=pack['rows'],pack['total'],t['n']
    check(type(total)==int and total>=0 and len(rows)==min(total,200),'length')
    check(pack['truncated']==(total>200),'truncated')
    check(t['pages']==[[1+i//n,total,min(n,total-i)] for i in range(0,max(1,len(rows)),n)],'page coverage')
    for ident,wf,attempt,commit,opened,updated,status,conclusion in rows:
        check(pos(ident) and ident not in all_ids,'duplicate run')
        all_ids.add(ident)
        check(stamp(opened) and start<=opened<end,'created')
    return rows


def choose(rows,cutoff,focus=None,prior=()):
    counts=Counter(raw=len(rows))
    seen=set()
    by_flow=defaultdict(list)
    for ident,wf,attempt,commit,opened,updated,status,conclusion in sorted(rows,key=lambda x:(x[4],x[0])):
        if not pos(wf) or type(commit)!=str or not re.fullmatch('[a-f0-9]{40}',commit):
            counts['missing']+=1
            continue
        if focus!=None and wf!=focus:
            counts['outside_workflow']+=1
            continue
        if (wf,commit) in seen:
            counts['duplicate']+=1
            continue
        seen.add((wf,commit))
        if (wf,commit) in prior:
            counts['history_sha']+=1
            continue
        if not pos(attempt) or not status or not stamp(updated) or updated<opened:
            counts['missing']+=1
        elif attempt!=1:counts['rerun']+=1
        elif status!='completed':counts['pending']+=1
        elif updated>=cutoff:counts['late']+=1
        elif conclusion not in ('success','failure'):counts['nonbinary']+=1
        elif focus!=None and len(by_flow[wf])>=24:counts['over_cap']+=1
        else:
            by_flow[wf].append(dict(id=ident,head_sha=commit,created_at=opened,updated_at=updated,conclusion=conclusion))
            counts['kept']+=1
    check(sum(counts.values())==2*len(rows),'accounting')
    best=min(by_flow,key=lambda w:(-len(by_flow[w]),w),default=None)
    labels=by_flow.get(best,[])
    details=dict(stages=dict(counts),valid_per_flow=sorted((w,len(v)) for w,v in by_flow.items()))
    return best,labels,details,seen


def dump(folder,name,obj,record):
    raw=(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    p=folder/name
    if record:
        with p.open('xb') as f:f.write(raw)
    check(p.read_bytes()==raw,name)
    print(name,len(raw),hashlib.sha256(raw).hexdigest())


def run(dec=False,record=False):
    pins=TABLE/'DESIGN.sha256'
    check(hashlib.sha256(pins.read_bytes()).hexdigest()=='a9eedecd386533642539a349b93cbf1fb5c0fac6d49bc9add0b462ca632bbf36','design')
    for line in pins.read_text().splitlines():
        digest,name=line.split('  ')
        check(hashlib.sha256((TABLE/name).read_bytes()).hexdigest()==digest,'design '+name)
    roster=json.loads((TABLE/'ROSTER.json').read_bytes())['repositories']
    meta=json.loads((ROOT/'METADATA.json').read_bytes())
    all_ids=set()
    history=read(ROOT,'nov')
    provenance=[]
    prior={}
    dataset=[]
    for i,(project,metadata,source) in enumerate(zip(roster,meta,history,strict=True),1):
        check(i==project['order']==metadata['order']==source['order'],'roster')
        row=dict(order=i,repo=project['repo'],status='unknown',workflow=None,history=[],targets=[])
        dataset.append(row)
        details=dict(order=i,state=source['state'])
        provenance.append(details)
        if not metadata['ok']:
            check(source['state']=='metadata','meta exclude')
            continue
        match=dict(project)
        for k in ('order','candidate','stratum'):match.pop(k)
        check(metadata['match']==dict(match,private=False),'metadata')
        rows=unpack(source,A,B,all_ids)
        if rows is None:continue
        wf,obs,log,seen=choose(rows,B)
        details.update(log)
        details.update(best=wf,selected=len(obs))
        prior[i]=seen
        if len(obs)<8:row['status']='ineligible'
        else:row.update(status='ok',workflow=wf,history=obs)
    check(len(dataset)==48,'recruitment')
    dump(ROOT,'NOV_COUNTS.json',provenance,record and not dec)
    dump(ROOT,'HISTORY.json',dataset,record and not dec)
    print('eligible',[r['order'] for r in dataset if r['status']=='ok'])
    print('nov stages',sum((Counter(r.get('stages',{})) for r in provenance),Counter()))
    if dec:
        provenance=[]
        for row,source in zip(dataset,read(TARGET,'dec'),strict=True):
            i=row['order']
            check(source['order']==i,'dec order')
            details=dict(order=i,state=source['state'])
            provenance.append(details)
            if row['status']!='ok':
                check(source['state'] in ('metadata','excluded'),'dec exclude')
                continue
            rows=unpack(source,B,C,all_ids)
            if rows is None:
                row['status']='unknown'
                continue
            _,labels,log,_=choose(rows,D,row['workflow'],prior[i])
            row.update(targets=labels)
            details.update(log)
        dump(TARGET,'DEC_COUNTS.json',provenance,record)
        dump(TARGET,'INPUT.json',dataset,record)
        print('dec stages',sum((Counter(r.get('stages',{})) for r in provenance),Counter()))
    print('states',Counter(r['status'] for r in dataset),'run IDs',len(all_ids))


if __name__=='__main__':
    run('--dec' in sys.argv,'--record' in sys.argv)
