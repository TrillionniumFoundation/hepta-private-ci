"""Cold verification without an optimizer. Process-local writes, reopen, stale edits and LIFO."""
from pathlib import Path
import json,sys,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_recover import verify,live,f,c,need,sha
from r9_shift import source,LOCK
import r7_journal as db
def verified(run_parent=True):
    need(__debug__,'enable assertions')
    parent=f.receipt.source()
    if run_parent:f.receipt.flow.run(parent)
    z=source()
    replay=verify(z['picks'],True)
    need(sha((json.dumps(replay,indent=1,sort_keys=True)+'\n').encode())==LOCK,'certificate')
    for i,law in enumerate(f.TRIALS):
        q=z['results'][law[0]]
        for tag in ['predecessor']+(['vs_r6']if i<6 else []):
            a=q[tag]
            need(a['net'][0]>=1000 and a['conditional'][1]<1000000,'nominal gate')
        if i<6:need(q['original']['conditional'][1]<10000000,'original')
    fields=list(f.origin())
    fields.append(live.install(fields[-1],z['picks']))
    need([sha(x)for x in fields[-2:]]==[z['previous'],z['after']],'field')
    edit=c.edits(*fields[-2:])
    need(set(edit)<=set(live.FREE),'disjoint update')
    rows=[r for r in parent['events']if r['status']=='candidate']
    rows.append(dict(status='candidate',ppm=z['ppm'],check=dict(ppm=z['ppm'],before=z['previous'],
                 after=z['after'],flips=edit)))
    return fields,rows
def exercise(fields,rows):
    policy=db.Policy(rows)
    rejects=[];receipts=[]
    with tempfile.TemporaryDirectory(prefix='r9_')as td:
        name=Path(td)/'run.db'
        q=db.connect(name)
        db.create(q)
        before,stack=db.check(q)
        need(before[-1]==fields[0]and not stack,'seed')
        stale=before[:4]
        def fail(label,op):
            x=db.check(q)
            try:op()
            except ValueError:pass
            else:raise ValueError('accepted '+label)
            need(db.check(q)==x and not q.in_transaction,'atomic rejection')
            rejects.append(label)
        def interrupt(target):
            def stop(mark):
                if mark==target:raise ValueError('injected')
            return stop
        seq=0
        for kind,order in [('write',range(3)),('undo',range(2,-1,-1))]:
            for i in order:
                row=rows[i]['check']
                ppm,ix=row['ppm'],row['flips']
                t=db.view(q)[:4]
                if kind=='write'and i==2:
                    fail('stale',lambda:policy.commit(q,stale,kind,ppm,ix))
                    fail('unknown',lambda:policy.commit(q,t,kind,ppm,ix[:-1]))
                    fail('request',lambda:policy.commit(q,t,kind,ppm+1,ix))
                    for target in ('log','head'):
                        fail('interrupted_'+target,lambda:policy.commit(q,t,kind,ppm,ix,observe=interrupt(target)))
                if kind=='undo' and i==2:
                    other=rows[1]['check']
                    fail('order',lambda:policy.commit(q,t,kind,other['ppm'],other['flips']))
                    fail('repeat',lambda:policy.commit(q,t,'write',ppm,ix))
                token=policy.commit(q,t,kind,ppm,ix)
                q.close();q=db.connect(name)
                head,stack=db.check(q)
                k=i+int(kind=='write')
                seq+=1
                need(head[:4]==token and seq==head[0]and len(stack)==k and fields[k]==head[-1],'readback')
                receipts.append([seq,kind,ppm,head[3]])
        fail('aba',lambda:policy.commit(q,stale,'write',rows[0]['ppm'],rows[0]['check']['flips']))
        q.close()
    return dict(rejected=rejects,events=receipts)
def endpoints(fields,rows):
    seed,first,old,new=fields
    need(seed==live.blank(seed)and first==live.blank(first)and old==live.blank(old),'padding history')
    forbidden=set(live.FREE)
    hot=set(live.decode(new))
    need(len(hot)==sum(map(len,source()['picks'])),'popcount')
    seen=set();count=0;compared=0;probes=0
    for n in f.NAMES:
        k=7 if n==64 else 4
        for u in range(49):
            for g in range(4 if n==64 else 17):
                for h in range(17-k):
                    for z in range(1<<k):
                        q=h+z.bit_count()
                        if n==64:
                            state=live.MID+(4*u+g)*live.A[-1]+live.compact(live.A,k,16,q,z)
                        else:state=live.late((n-80)//16,u,g,16,q,z)
                        for sign in (-1,1):
                            cc,Q,Z,G=(u,q,z,g)if sign==1 else (48-u,16-q,(1<<k)-1-z,g if n==64 else 16-g)
                            if n==64:addr,neg=(4*cc+g)*272+Q*16+Z%16,False
                            else:addr,neg=(4*cc+Q//15)*272+1+Q%15,cc<=20 and Q<=8
                            raw,flip,j=live.addresses(state,sign)
                            need((addr,neg)==(raw,flip)and addr not in forbidden,'alias')
                            need(f.key(n,j-f.BASES[n])==(cc,G,Q,Z),'decode')
                            count+=1
                            if sign==1:
                                need(j==len(seen),'permutation')
                                seen.add(j)
                            if j in hot or j+1 in hot or j-1 in hot or not j%4096:
                                b=bool(old[addr//8]>>(addr%8)&1)^neg
                                expected=-sign if b else sign
                                need(live.act(state,sign,old)==expected,'base')
                                need(live.act(state,sign,new)==(-expected if j in hot else expected),'word')
                                compared+=2
    need(count==2*f.COUNT and len(seen)==f.COUNT,'coverage')
    for n in (0,1,live.CAPACITY):
        keys=list(range(n))
        w=live.write(old,keys)
        need(live.decode(w)==keys and live.blank(w)==old,'round trip')
        probes+=1
    for bad in ([0,0],[1,0],[f.COUNT],[False],[-1],list(range(live.CAPACITY+1))):
        try:live.write(old,bad)
        except ValueError:probes+=1
        else:raise ValueError('malformed list')
    try:live.decode(c.apply(new,[live.FREE[-1]]))
    except ValueError:probes+=1
    else:raise ValueError('noncanonical')
    return dict(ordered_addresses=len(seen),states_and_signs=count,binary_search=compared,codec_tests=probes)
def main():
    fields,rows=verified()
    return dict(lock=LOCK,transactions=exercise(fields,rows),addresses=endpoints(fields,rows))
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
