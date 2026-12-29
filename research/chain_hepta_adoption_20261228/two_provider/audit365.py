"""Reconstruct P365 costs and generations from compact JSON receipts only."""
from pathlib import Path
import hashlib
import json
import sys

N=(144,2204,2204,2204,2204,2204)
PRIMARY={'F':{0:'B',1:'A',2:'B',3:'A',4:'B',5:'A'},'M':{0:'B',1:'A',2:'B',3:'B',4:'B',5:'A'}}
SLOTS={'A':{0,1,3,5},'B':{0,2,3,4}}
KNOWN={
    'F':['9abfa348615a64f986f104d23b1b5533b5761b30ee2fda588b4ed76b9b901b6a',
         'c9b4de5bb25e4977ff1de1e9a593468a6185a90af26d10a3acc07482e47bbacd'],
    'M':['72b6c7de97afb6e2bcedc450d19d7ef3ecbcb87aa7b0936e7f7ab345ebf78689',
         'd17165d41b750bb0235e3d4db1e816ec285f6975d360d18c9169e40e3d2e704c']}


def check(x,field):
    if not x:raise ValueError(field)


def hash32(s):
    raw=bytes.fromhex(s)
    check(len(raw)==32 and s==raw.hex(),'digest')
    return raw


def check_interval(r,lo=0,hi=2**64):
    check(lo<=r['start']<=r['stop']<=hi,'local order')
    return r['stop']


def catalog(p):
    check_interval(p)
    ids=p['ids']
    check(p['model']==KNOWN and set(ids)==set('FM') and all(len(seq)==6 for seq in ids.values()),'contract')
    shared=ids['F'][0]==ids['M'][0]
    check(p['shared_header']==shared,'header policy')
    blob=b'I365'+bytes([shared])+b''.join(hash32(s) for s in
        [KNOWN['F'][0],KNOWN['M'][0]]+ids['F']+ids['M'][int(shared):])
    check(hashlib.sha256(blob).hexdigest()==p['pin'] and p['index_B']==len(blob),'root')
    costs={}
    for h in 'AB':
        seen=set()
        for version in ids.values():
            for i in SLOTS[h]:
                key=version[i]
                check(costs.setdefault(key,N[i])==N[i],'length')
                seen.add(key)
        check(sum(costs[key]for key in seen)+len(blob)+7==p['packages'][h][0]<55*1024,'package size')
        hash32(p['packages'][h][1])
    check(sum(costs.values())==p['unique_B'],'deduplicated size')
    return ids


def expected(p,v,h,slots):
    check(v in KNOWN and h in SLOTS and slots and slots==sorted(set(slots)) and set(slots)<=SLOTS[h],'ownership')
    bits=sum(1<<i for i in slots)
    return '51333635'+p['pin']+(v+h).encode().hex()+bytes([bits]).hex()


def responses(p,serves):
    records={}
    deployment={}
    for serve in serves:
        check_interval(serve)
        h=serve['role']
        check(p['pin']==serve['pin'] and p['packages'][h][0]==serve['package_B'],'provider')
        t=serve['start']
        for x in serve['replies']:
            t=check_interval(x,t,serve['stop'])
            q=expected(p,x['version'],h,x['tiles'])
            body=sum(N[i] for i in x['tiles'])
            check(x['request_hex']==q and x['request_B']==39 and x['response_B']==39+body and x['body_B']==body,'reply')
            hash32(x['sha'])
            pair=(x['sha'],body+39)
            check(records.setdefault(q,pair)==pair,'same response')
            deployment[h]=deployment.get(h,0)+body+39
    return records,deployment


def reconcile(p,sent,gets):
    ids=p['ids']
    have=set()
    materialized=set()
    active=None
    end=0
    steps=[]
    totals={'A':0,'B':0}
    for r in gets:
        end=check_interval(r,end)
        v=r['version']
        check(r['pin']==p['pin'] and r['previous']==active and v in KNOWN,'pointer input')
        cached=sum(b for b,k in zip(N,ids[v]) if k in have)
        check(cached==r['cached_B'],'cache')
        rows=r['accepted']
        size=0
        for h,x in rows.items():
            check_interval(x,r['start'],end)
            q=expected(p,v,h,x['tiles'])
            check(x['request_hex']==q and sent[q]==(x['sha'],x['response_B']),'source -> receiver')
            for i in x['tiles']:
                k=ids[v][i]
                check(k not in have,'no duplicate import')
                have.add(k)
                size+=N[i]
                totals[h]+=N[i]
        req=39*len(rows)
        check([r[k]for k in ('request_B','response_B','wire_B','control_B','body_B')]==
              [req,req+size,2*req+size,2*req,size],'conservation')
        todo=set(ids[v])-have
        by_slot={'A':[],'B':[]}
        missing=0
        for i,k in enumerate(ids[v]):
            if k in todo:
                by_slot[PRIMARY[v][i]].append(i)
                missing+=N[i]
                todo.remove(k)
        resume=r['resume_AB']
        check(resume['online']=='AB' and resume['version']==v and not resume['unavailable']
              and resume['unavailable_B']==0 and resume['body_B']==missing,'resume')
        for h,which in by_slot.items():
            req2=resume['requests'].get(h)
            if which:
                check(req2==dict(tiles=which,request_hex=expected(p,v,h,which),body_B=sum(N[i]for i in which)),'resumable')
            else:
                check(req2 is None,'already present')
        check(r['ready']==(missing==0) and r['created']==(missing==0 and v not in materialized),'completion')
        if not missing:
            materialized.add(v)
            if active is None or active['version']!=v:
                active=dict(pin=p['pin'],version=v,packed=KNOWN[v][0],expanded=KNOWN[v][1],
                            generation=1 if active is None else active['generation']+1)
        check(active==r['active'],'pointer result')
        steps.append([v,cached,size,missing,2*req,active['generation'] if active else 0,end-r['start']])
    return dict(steps=steps,body_B=sum(totals.values()),sources_B=totals,wire_B=sum(a[2]+a[4]for a in steps),
                control_B=sum(a[4]for a in steps),active=active['version'] if active else None)


def review(p,servers,groups):
    catalog(p)
    sent,deployment=responses(p,servers)
    return dict(pin=p['pin'],shared_header=p['shared_header'],catalog_B=p['index_B'],unique_B=p['unique_B'],
        deployed_packages_B=sum(x[0]for x in p['packages'].values()),generated_responses_B=deployment,
        fields=['version','preexisting_B','received_B','remaining_AB_B','control_B','generation','get_ns'],
        stores=[reconcile(p,sent,g)for g in groups])


def main(args):
    def load(path):return json.loads(Path(path).read_bytes())
    p=load(args[0])
    serves=[]
    groups=[]
    for arg in args[1:]:
        if arg=='--':
            groups.append([])
        elif groups:
            groups[-1].append(load(arg))
        else:
            serves.append(load(arg))
    check(serves and groups and all(groups),'PACK SERVE... -- GET... [-- GET...]')
    return review(p,serves,groups)


if __name__=='__main__':print(json.dumps(main(sys.argv[1:]),sort_keys=True,separators=(',',':')))
