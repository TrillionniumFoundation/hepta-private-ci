"""Sealed replay and exact paired scoring against the already-used WikiSQL views."""
from pathlib import Path
from collections import Counter,defaultdict
import gzip,json,hashlib,copy
from sheet_split import check,sha,canonical,write
from rq_judge import exact,compare
from rq_sql import execute
from r2q_frame import frame
from r3q_audit import session,PARENT
from r3q_policy import ARMS,MODES,Decoder,same
from r3q_measure import Switch
import r2q_main
HERE=Path(__file__).resolve().parent
SRC=('r3q_measure.py','r3q_schema.py','r3q_audit.py','r3q_policy.py','r3q_replay.py','r3q_facets.py','r2q_symmetry.py','r2q_ceiling.py')
def checksum(a):
    check(r2q_main.bind(a)==PARENT,'parent')
    names={k:sha((HERE/k).read_bytes())for k in SRC}
    return dict(parent=PARENT,sources=names,facets=sha((a.dest/'r3q_facets.json').read_bytes()),patch=sha((a.dest/'r3q_packet.json').read_bytes()))
def model(a,folder):
    b=copy.copy(a);b.out=folder
    head,child,parent,compiled=r2q_main.load(b)
    packet=json.loads((a.dest/'r3q_packet.json').read_bytes())
    switch=Switch(packet['enabled'],child.vm)
    check(switch.digest==packet['after']and Switch().digest==packet['before']==packet['restored'],'switch')
    from r3q_facets import Facets
    switch.facets=Facets(a.dest,child.vm)
    return head,child,switch,compiled
def replay(a):
    pin=checksum(a)
    table,q,groups,meta=frame(a.data,a.split)
    folder=a.dest/a.split
    folder.mkdir(mode=0o700)
    head,child,switch,compiled=model(a,folder)
    d=Decoder(table,head,child,switch)
    digest=hashlib.sha256()
    with (folder/'private_r3q.gz').open('xb')as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=3)as out:
        for (k,text),(_,clean)in zip(q,groups,strict=True):
            if clean:answers=d.predict(k,text)
            else:answers=None
            b=canonical(answers).rstrip(b'\n')+b'\n'
            digest.update(b);out.write(b)
    check(d.c['input']==meta['clean_n'],'denominator')
    rec=dict(protocol=pin,split=a.split,data=meta,compiled=compiled,predictions=digest.hexdigest(),transport=d.c,
             clock=head.bank.details(),control=head.hia.details(),accumulator=child.vm.details())
    seal=write(folder/'r3q_seal.json',rec)
    print('replay',seal,d.c,flush=True)
    return seal
def lines(a,seal):
    folder=a.dest/a.split
    e=(folder/'r3q_seal.json').read_bytes()
    check(sha(e)==seal,'forecast')
    rec=json.loads(e)
    check(rec['protocol']==checksum(a)and rec['split']==a.split,'release')
    path=folder/'private_r3q.gz'
    h=hashlib.sha256()
    with gzip.open(path,'rb')as f:
        for line in f:h.update(line)
    check(h.hexdigest()==rec['predictions'],'predictions')
    return path,rec['data']
def score(a,seal):
    saved,view=lines(a,seal)
    path,t,q,groups,meta,refs,conn,database=session(a)
    check(meta==view,'data')
    stats=defaultdict(Counter);pairs=defaultdict(Counter)
    def measure(k,ty,z):
        key=canonical(z)
        if key not in cache:cache[key]=compare(conn,k,ty,z,gold,truth)
        return cache[key]
    with gzip.open(saved,'rb')as f,gzip.open(path,'rb')as base:
        for (k,text),z,(group,clean),line,record in zip(q,refs,groups,f,base,strict=True):
            forecast=json.loads(line)
            if not clean:
                check(forecast is None,'unscored');continue
            b=json.loads(record)
            ty=t[k]['types'];gold=[z['sel'],z['agg'],z['conds']]
            truth=execute(conn,k,ty,gold,True)
            cache={}
            old=measure(k,ty,b['edited']);was_sum=z['agg']==4
            gate=b['gate']is not None
            arms={'old':b['old'],'edited':b['edited']}
            for mode in MODES:
                for arm in ARMS:arms[mode+'_'+arm]=forecast[mode][arm]
            for name,prop in arms.items():
                issued,logical,executed,joint,rows,done=measure(k,ty,prop)
                changed=not same(prop,b['edited'])
                oldhit=bool(old[3])
                stats[name].update(n=1,issued=issued,logical=logical,executed=executed,joint=joint,
                    rows=rows,done=done,sum_truth=was_sum,sum_joint=joint*was_sum,
                    sum_issued=int(bool(prop)and prop[1]==4),gain=int(joint and not oldhit),
                    harm=int(oldhit and not joint),sum_gain=int(joint and not oldhit and was_sum),
                    sum_harm=int(oldhit and not joint and was_sum),gate=gate,
                    gate_changed=int(gate and changed),changed=changed,bytes_changed=prop!=b['edited'])
                pairs[name][group]+=joint-old[3]
    conn.close()
    for k,v in pairs.items():
        stats[k].update(group_win=sum(i>0 for i in v.values()),group_harm=sum(i<0 for i in v.values()),
                          group_tie=sum(i==0 for i in v.values()))
        check(stats[k]['joint']==stats['edited']['joint']+stats[k]['gain']-stats[k]['harm'],'pair')
    check(stats['edited']['n']==meta['clean_n'],'denominator')
    if not stats['pinned_base']['changed']:
        check(not stats['pinned_protected']['gate_changed'],'gate')
        if a.split=='train':check(not stats['pinned_protected']['harm'],'safety')
    result=dict(seal=seal,split=a.split,parent=a.pin,database=database,stats=stats)
    print(write(a.dest/a.split/'r3q_score.json',result))
    for k,v in stats.items():
        print(k,*(v[x]for x in ('joint','sum_joint','gain','harm','gate_changed','changed','bytes_changed')))
    return result
