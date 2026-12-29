"""Reconcile only P371 JSON receipts. No payload or provider access."""
import json, hashlib, sys
from pathlib import Path

REF={
'F':['9abfa348615a64f986f104d23b1b5533b5761b30ee2fda588b4ed76b9b901b6a',
     'c9b4de5bb25e4977ff1de1e9a593468a6185a90af26d10a3acc07482e47bbacd'],
'M':['72b6c7de97afb6e2bcedc450d19d7ef3ecbcb87aa7b0936e7f7ab345ebf78689',
     'd17165d41b750bb0235e3d4db1e816ec285f6975d360d18c9169e40e3d2e704c']}
HALF=[72]+[1102]*5
ROLES='ABC'


def need(ok,label):
    if not ok:raise ValueError(label)


def digest(b):
    return hashlib.sha256(b).digest()


def raw(hexstring):
    b=bytes.fromhex(hexstring)
    need(len(b)==32 and b.hex()==hexstring,'digest')
    return b


def request(pin,v,h,which):
    need(which==sorted(set(which)) and which and set(which)<=set(range(6)),'tile set')
    return '51333731'+pin+(v+h).encode().hex()+('%02x'%sum(2**i for i in which))


def catalogue(pack):
    ids=pack['ids']
    need(pack['model']==REF and set(ids)=={'F','M'},'release')
    tabs={}
    for tag in 'TABC':
        cells=[ids[v][tag] for v in 'FM']
        need(all(len(c)==6 for c in cells),'table')
        tabs[tag]=b''.join(raw(k)for row in cells for k in row)
    prefix=b'I371'+raw(REF['F'][0])+raw(REF['M'][0])+tabs['T']
    index=prefix+b''.join(tabs[r]for r in ROLES)
    pin=digest(b'X371'+digest(prefix)+b''.join(digest(tabs[r]) for r in ROLES)).hex()
    need(pack['index']==[1604,digest(index).hex()]and pack['pin']==pin,'manifest')
    need(pack['requests']=={v:{r:request(pin,v,r,list(range(6))) for r in ROLES}for v in 'FM'},'full plans')
    need(set(pack['packages'])==set(ROLES),'roles')
    for n,key in pack['packages'].values():
        need(n==11265 and raw(key),'package')
    return ids


def emissions(pack,receipts):
    sent={}
    emitted={r:0 for r in ROLES}
    for obs in receipts:
        h=obs['role']
        need(obs['pin']==pack['pin'] and pack['packages'][h]==obs['package'],'pinned sender')
        need(obs['start']<=obs['stop'] and obs['replies'],'source stage')
        for v,item in obs['replies'].items():
            slots=item['slots']
            token=request(pack['pin'],v,h,slots)
            need(token==item['request'] and v in REF,'request')
            size,key=item['file']
            need(size==39+sum(HALF[i]for i in slots) and raw(key),'response file')
            need(sent.setdefault(token,item)==item,'consistent serving')
            emitted[h]+=size
    return sent,emitted


def needs(pin,v,have,ids):
    wanted={r:[]for r in ROLES}
    coverage=[]
    for i in range(6):
        avail=[r for r in ROLES if ids[v][r][i] in have]
        coverage.append(len(avail))
        for h in ROLES:
            if len(avail)>=2:break
            if h not in avail:
                avail.append(h)
                wanted[h].append(i)
    return dict(requests={h:request(pin,v,h,t)for h,t in wanted.items() if t},missing_tiles=[],
                body_B=sum(HALF[i]for slots in wanted.values()for i in slots),coverage=coverage)


def replay(pack,events,sent):
    ids=pack['ids']
    pin=pack['pin']
    have=set()
    steps=[]
    repairs=[]
    last=0
    active=None
    totals={h:0 for h in ROLES}
    seen=set()
    for obs in events:
        need(obs['pin']==pin and last<=obs['start']<=obs['stop'],'receiver local order')
        last=obs['stop']
        if 'restored_B'in obs:
            role=obs['role']
            need(obs['package']==pack['packages'][role] and obs['sources']==ROLES.replace(role,''),'repair package')
            need(obs['source_B']==22328 and obs['restored_B']==11164,'repair cost')
            need(all(set(ids[v][r])<=have for v in 'FM' for r in obs['sources']),'cached sources')
            repairs.append(role)
            continue
        v=obs['version']
        need(obs['previous']==active and obs['before']==needs(pin,v,have,ids),'initial state')
        size=0
        for h,rec in obs['received'].items():
            slots=rec['slots']
            token=request(pin,v,h,slots)
            need(sent[token]==rec and rec['request']==token,'message binding')
            for i in slots:
                key=ids[v][h][i]
                need(key not in have and sum(ids[v][r][i]in have for r in ROLES)<2,'novel and useful')
                have.add(key)
                totals[h]+=HALF[i]
                size+=HALF[i]
            seen.add(token)
        req=39*len(obs['received'])
        need([obs[k] for k in ['logical_request_B','response_B','body_B','logical_wire_B']]==
             [req,req+size,size,2*req+size],'bytes')
        after=needs(pin,v,have,ids)
        need(after==obs['after'] and obs['ready']==(after['body_B']==0),'resolution')
        if obs['ready'] and (active is None or active['version']!=v):
            active=dict(pin=pin,version=v,packed=REF[v][0],expanded=REF[v][1],
                        generation=1 if active is None else active['generation']+1)
        need(obs['active']==active,'atomic generation')
        steps.append([v,size,2*req,after['body_B'],active['generation'] if active else 0,obs['stop']-obs['start']])
    return dict(body_B=sum(totals.values()),source_B=totals,frame_ids=len(seen),repairs=repairs,
        control_B=sum(s[2]for s in steps),logical_wire_B=sum(s[1]+s[2]for s in steps),steps=steps)


def review(pack,servers,groups):
    ids=catalogue(pack)
    sent,emitted=emissions(pack,servers)
    distinct=len(set(ids['F']['T']+ids['M']['T']))
    chip_keys={k for v in 'FM' for h in ROLES for k in ids[v][h]}
    return dict(pin=pack['pin'],index_B=1604,distinct_tiles=distinct,distinct_shares=len(chip_keys),
        deployments_B=3*11265,generated_response_B=emitted,unique_response_B=sum(r['file'][0]for r in sent.values()),
        fields=['version','payload_B','logical_control_B','still_needed_B','generation','get_ns'],
        stores=[replay(pack,events,sent) for events in groups])


def main(args):
    def read(f):return json.loads(Path(f).read_bytes())
    servers=[]
    groups=[]
    for name in args[1:]:
        if name=='--':groups.append([])
        elif groups:groups[-1].append(read(name))
        else:servers.append(read(name))
    need(servers and groups and all(groups),'PACK SERVE... -- GET... [REPAIR] [-- GET...]')
    return review(read(args[0]),servers,groups)


if __name__=='__main__':print(json.dumps(main(sys.argv[1:]),sort_keys=True,separators=(',',':')))
