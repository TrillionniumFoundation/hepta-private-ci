"""Post-only independent proof reader for compressed split receipts. Replays issued ancestors, no selection by scores."""
from audit import *
def signals(c):
    # Re-extract frozen checks using only the submitted candidate records and winning relation vocabulary.
    candidate,e=c['bound']
    r=tuple(p[1] for p in e['winner'])
    bits=(len(r)!=2,len(r)>3,e['groups']!=e['winning'],e['winning']!=1,e['eligible']!=e['terminals'],
          e['eligible']>=3,*[c[k][0]['agree']==candidate['agree'] for k in ('atoms','mixed')],
          len(set(r))!=len(r),r[0] in (19,20,36,131,159,276,740),r[-1] in (19,20,36,131,159,276,740),
          any(x in (17,27,495,1376) for x in (r[0],r[-1])),any(x in (6,35,1037,1308) for x in r),
          any(x in (22,25) for x in r),any(x in (112,127,170,176,178) for x in r))
    return sum(1<<j for j,x in enumerate(bits) if x)
def import_input(root,t):
    records=iter(signals(p) for p in json.loads((root/'mq_world_blind'/(t+'_answers.json')).read_bytes()) if p['bound'][0]['agree'])
    result=[[(a,next(records),y) for a,d,y in sample] for sample in dataset(root,t)]
    assert next(records,None) is None
    return result
def decode(bits):
    predicates={}
    for i in range(64):
        block=vacant[576+i*14:576+(i+1)*14]
        rank=sum(2**j for j,pos in enumerate(block[:10]) if pos in bits)
        code=sum(2**j for j,pos in enumerate(block[10:]) if pos in bits)
        if not code:assert not rank
        else:
            assert rank<576 and valid[rank] not in predicates
            predicates[valid[rank]]=code
    return predicates
def output(bits,route,a,v):
    extra=a in route and bool((1<<(route[a]-1))&v)
    return int(codes[a,3 if extra else 2] in bits)
def check(label,blocks,receipt,report,shadow,mode):
    bits=BASE
    saved=[]
    for action in receipt['setup']:
        saved.append(sha(as_f32(bits)))
        bits=delta(bits,action)
    assert decode(bits)=={}
    assert all((codes[a,h] in bits)==old(a) for a in valid for h in (2,3))
    published=[(bits,{})]
    prediction=[]
    full=[]
    locked=set()
    query=[]
    legacy=BASE
    for n,part in enumerate(blocks,1):
        entry=receipt['trail'][n-1]
        block=[(a,v,y) for row in part for a,v,y in row]
        pred=[output(bits,published[-1][1],a,v) for a,v,y in block]
        reference=[int(a in legacy) for a,v,y in block]
        assert entry['token']==sha(pack(([(a,v) for a,v,y in block],pred,reference)))
        prediction.extend((a,y,p) for (a,v,y),p in zip(block,pred))
        for action in shadow['batches'][n-1]['edits']:
            if action['kind']=='issued':legacy=delta(legacy,action)
        previous=published[-1]
        for action in entry['steps']:
            saved.append(sha(as_f32(bits)))
            bits=delta(bits,action)
        maps=decode(bits)
        published.append((bits,maps))
        full.extend(block)
        query.extend((a,v,y) for a,v,y in block)
        # For each released selector, independently enumerate exact witnesses on that prefix.
        for a,code,z,o in entry['edits']:
            domain=[(x,y) for s,x,y in full if s==a]
            candidates=[(i,pol,1-pol) for i in range(1,16) for pol in (0,1)
                        if all((int(bool(x&(1<<(i-1))))^pol)==y for x,y in domain)]
            assert maps[a]==code
            if mode=='SPLIT':assert candidates[0]==(code,z,o)
            assert output(bits,maps,a,0)==z and output(bits,maps,a,32767)==o
        hard_filtered=[0,0]
        active=sorted({a for a,v,y in full if (a in legacy)!=old(a)})
        assert len(active)<=64
        for a in active:
            domain=Counter((v,y) for s,v,y in full if s==a)
            if len({y for v,y in domain})<2:continue
            before={v:output(*previous,a,v) for v,y in domain}
            candidates=[]
            for op in range(16):
                for z in (0,1):
                    verdict={v:((int(bool(v&(1<<(op-1))))^z) if op else z) for v in before}
                    if any(before[v]==y and verdict[v]!=y for v,y in domain):continue
                    harm=sum(n for (v,y),n in domain.items() if verdict[v]!=y)
                    cost=sum(n*(1 if y else 4) for (v,y),n in domain.items() if verdict[v]!=y)
                    candidates.append((harm,cost))
            best=min(candidates)
            hard_filtered[0]+=best[0]
            hard_filtered[1]+=sum(domain[v,1-h] for v,h in before.items() if domain[v,h])
            if mode=='REFINE':
                errors=[(y,n) for (v,y),n in domain.items() if output(bits,maps,a,v)!=y]
                assert best==(sum(n for y,n in errors),sum(n*(1 if y else 4) for y,n in errors))
        successes={i for i,(a,v,y) in enumerate(full) if output(*published[-1],a,v)==y}
        locked.update(i for i,(a,v,y) in enumerate(full) if output(*previous,a,v)==y)
        assert locked<=successes
        locked.update(successes)
        # Retrospective demand: some published version, before or after the arrival date, can do it.
        missed=[a for a,v,y in full if output(bits,maps,a,v)!=y and any(output(b,r,a,v)==y for b,r in published)]
        assert len(missed)==entry['shortfall'] and sorted(set(missed))==entry['failures']
    assert [p['sha256'] for p in receipt['undo']]==saved[::-1]
    assert as_f32(bits)==zlib.decompress(base64.b64decode(receipt['head']['F32']['zlib_f32']))
    assert report['pre']==summary(prediction)
    assert report['final']==summary([(a,y,output(bits,maps,a,v)) for a,v,y in full])
    evidence=defaultdict(Counter)
    for a,v,y in full:
        if any(output(b,r,a,v)==y for b,r in published):evidence[a][v,y]+=1
    lower=[0]*3
    for a,c in evidence.items():
        yes=sum(value for (x,g),value in c.items() if g==1)
        no=sum(c.values())-yes
        if not min(yes,no):continue
        best=min(yes,no)
        for j in range(15):
            bad=sum(value for (x,y),value in c.items() if ((x>>j)&1)!=y)
            best=min(best,bad,yes+no-bad)
        unrestricted=sum(min(c[x,0],c[x,1]) for x in {x for x,y in c})
        losses=[min(yes,no),best,unrestricted]
        assert losses==report['cases'][str(a)]['losses']
        lower=[a+b for a,b in zip(lower,losses)]
    return dict(before_last_hard_one_or_all=hard_filtered,checked=len(full),protected=len(locked),historical_losses=0,
        retrospective_losses=len(missed),best_fixed_or_one_or_all=lower,selector_count=len(maps),
        selectors=[[a,maps[a]] for a in sorted(maps)])
def independent(root,mode):
    assert mode in ('REFINE','SPLIT')
    data=read(mode+'.json')
    archive=json.loads(zlib.decompress(base64.b64decode((D/(mode+'.z.base64')).read_bytes())))
    shadow=json.loads(zlib.decompress(base64.b64decode((D/'AUDIT.z.base64').read_bytes())))
    log={}
    for name,(pages,cut) in orders(import_input(root,'dev'),import_input(root,'new')).items():
        log[name]=check(name,pages,archive[name],data['streams'][name],shadow[name]['keep3'],mode)
    print(pack(log).decode())
if __name__=='__main__':
    assert __debug__
    independent(Path(sys.argv[1]).resolve(),sys.argv[2])
