"""Frozen prior options, local symbolic paths and a separate final grading pass."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_orbit_single as kernel
from mq_orbit import OPEN,EMPTY,image,decide,joint,terminal,check
from mq_visible import load,sha,PINS,walk,task
def ranked(q,parser):
    tokens=normal(q).split()
    eligible={}
    for i in range(len(tokens)):
        for j in range(i+1,min(len(tokens),i+parser.longest)+1):
            key=' '.join(tokens[i:j])
            for src in parser.alias.get(key,()):
                if len(key)>eligible.get(src,(0,))[0]:eligible[src]=len(key),i,j
    if not eligible:return {}
    ranked=[]
    for src,(n,i,j) in eligible.items():
        if n!=max(x[0] for x in eligible.values()):continue
        line=' '+' '.join(tokens[:i]+['entity']+tokens[j:])+' '
        active={}
        for k,words in parser.lex.items():
            hits=[(w,line.index(' '+t+' ')) for t,w in words if ' '+t+' ' in line]
            if hits:
                v=max(a for a,b in hits)
                active[k]=v,min(b for a,b in hits if a==v)
        for path in parser.options(src):
            score=-5*(len(path)-2)+sum(active.get(p,(0,0))[0] for p in set(path))
            score-=8*(len(path)-len(set(path)))
            if path[-1] in active and active[path[-1]][1]<24:score+=4
            if path[-1]=='P495' and ' country ' in line:score+=1
            ranked.append((score,src,path))
    return {(node,path):score for score,node,path in ranked}

def unique(pool):
    if not pool:return None
    m=max(pool.values());top=[k for k,v in pool.items() if v==m]
    return top[0] if len(top)==1 else None

def first(a,b):return b if a[0] is None else a

def arms(pools,raw,images):
    together=joint(pools)
    for pool,q in zip(pools,raw,strict=True):
        check(unique(pool)==q,'parser')
        locked=(terminal(images['free'][q]),'single' if images['free'][q] is not OPEN else 'open') if q else (None,'tie' if pool else 'no_parse')
        v=dict(locked=locked)
        v['agree']=decide(pool,images['free'])
        v['locked_cover']=decide(pool,images['cover'])
        v['all_cover']=decide(pool,images['cover'],'all')
        v['rank_cover']=decide(pool,images['cover'],'feasible')
        v['rank_order']=decide(pool,images['ordered'],'feasible')
        v['patch_cover']=first(locked,v['locked_cover'])
        v['patch_rank']=first(locked,v['rank_cover'])
        # Retrospective extra check. Prefer an all-option conclusion;
        # retain unconditional agreement everywhere else.
        v['all_first']=first(v['all_cover'],v['agree'])
        v['shared_all']=decide(together,images['cover'],'all')
        v['shared_rank']=decide(together,images['cover'],'feasible')
        v['shared_free']=decide(together,images['free'])
        yield v

def predict(a,d,u,E,old,new,scripts,wide):
    global normal
    sys.path.insert(0,str(scripts))
    import mq_english,mq_facts
    normal=mq_english.norm
    nd=mq_facts.graph(a)[1]
    names=dict(nd)
    for k,entries in mq_facts.graph(json.loads(wide.read_bytes()))[1].items():
        if k not in names and len(entries)==1:names[k]=entries
    parser=mq_english.Parser(nd,d,d)
    preds=defaultdict(list);rates=Counter();stats=Counter()
    h=hashlib.sha256()
    support=[];checked=0
    worlds=(('old',d,nd),('new',u,names))
    left=map(json.loads,(old/'predictions.jsonl').read_bytes().splitlines())
    right=map(json.loads,(new/'answers.jsonl').read_bytes().splitlines())
    for i,(c,f,g) in enumerate(zip(a[600:],left,right,strict=True)):
        raw=[task(row['parse']) for row in f['english']]
        pools=[ranked(s,parser) for s in c['questions']]
        keys=set().union(*pools)
        stats['prior_options']+=sum(map(len,pools))
        stats['source_union_per_case']+=len(keys)
        stats['no_common_source_or_route']+=not joint(pools)
        stats['no_pool']+=sum(not x for x in pools)
        stats['unique']+=sum(bool(x) for x in raw)
        e=E[i]
        display={r['target_new']['id']:r['target_new']['str'] for r in c['requested_rewrite']}
        for (tag,graph,labels),evidence in zip(worlds,(f,g),strict=True):
            def render(x):
                if x is None:return None
                if x in display:return display[x]
                if len(labels.get(x,()))==1:return next(iter(labels[x]))
                return None
            imgs={mode:{k:image(graph,e,k,mode) for k in keys} for mode in ('free','cover','ordered')}
            for q in keys:
                f0=imgs['free'][q];h0=imgs['cover'][q];o0=imgs['ordered'][q]
                check(f0 is OPEN or (h0 is not OPEN and h0<=f0),'cover enlargement')
                check(h0 is OPEN or (o0 is not OPEN and o0<=h0),'order enlargement')
                rates[tag+'/options']+=1
                rates[tag+'/forced_unknown']+=f0 is OPEN and terminal(h0) is not None
                rates[tag+'/order_changes']+=h0!=o0
                rates[tag+'/excluded']+=h0==EMPTY
            for j,(forecast,w) in enumerate(zip(arms(pools,raw,imgs),evidence['english'],strict=True)):
                direct=kernel.predict(c['questions'][j],e,graph,parser)
                check(set(direct)=={'agree','all_cover','rank_cover','locked_cover'},'portable arms')
                for arm,value in direct.items():
                    check(forecast[arm][0]==value,'portable prediction');checked+=1
                pool=pools[j]
                use=[q for q in pool if imgs['cover'][q]!=EMPTY]
                best=max((pool[q] for q in use),default=None)
                support.append((tag,i,j,frozenset(pool),frozenset(q for q in use if pool[q]==best)))
                x=forecast['locked'][0]
                check([x,render(x)]==w['votes'][2][:2],'sealed output')
                new_row={a:(node,render(node),state) for a,(node,state) in forecast.items()}
                preds[tag].append((i,new_row))
                h.update(json.dumps(new_row,sort_keys=True,separators=(',',':')).encode()+b'\n')
            ctrl=c['orig']['triples']
            task0=ctrl[0][0],tuple(key[1] for key in ctrl)
            v={}
            for mode in ('free','cover','ordered'):
                val=image(graph,e,task0,mode);x=terminal(val)
                v[mode]=x,render(x),('single' if x is not None else 'open' if val is OPEN else 'disagree' if val else 'incompatible')
            check(list(v['free'][:2])==evidence['structured'][2][:2],'structured')
            preds[tag+'_ctrl'].append((i,v))
            h.update(json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n')
    return dict(signature=h.hexdigest(),profile=dict(stats),walks=dict(rates),portable_checked=checked,
                portable_sha256=sha(Path(kernel.__file__).read_bytes())),preds,support

def alignment(preds,a,support):
    # Post-prediction diagnosis only. Original structured requests are never
    # present in single-question inference or the per-question ranking.
    z=defaultdict(Counter)
    for tag,i,j,pool,winners in support:
        c=a[600+i]
        seq=c['orig']['triples']
        intended=seq[0][0],tuple(k[1] for k in seq)
        present=intended in pool
        included=intended in winners
        truth=c['orig']['new_triples'][-1][2]
        ctrl=preds[tag+'_ctrl'][i][1]['cover']
        check(ctrl[2] in ('open','single'),'structural support')
        check(ctrl[0] is None or ctrl[0]==truth,'forced gold consistency')
        row=preds[tag][i*3+j][1]
        z[tag]['intended_available']+=present
        z[tag]['intended_wins']+=included
        z[tag]['intended_available_forced']+=present and ctrl[0] is not None
        for policy,in_set in [('all_cover',present),('rank_cover',included)]:
            x=row[policy][0]
            if in_set:
                check(x is None or x==ctrl[0],'support violation')
                z[tag][policy+'_certified']+=x is not None
                z[tag][policy+'_forced_lost_to_other_options']+=x is None and ctrl[0] is not None
            elif x is not None:
                z[tag][policy+('_outside_good' if x==truth else '_outside_wrong')]+=1
                if x!=truth:
                    z[tag][policy+('_intent_absent_wrong' if not present else '_rank_cut_wrong')]+=1
    return {k:dict(v) for k,v in z.items()}

def grade(preds,a):
    # This is the sole access to final ID and answer strings. Frozen predictions above.
    labels=[]
    for c in a[600:]:
        labels.append((c['orig']['new_triples'][-1][2],normal(c['new_answer']),
                       {normal(v) for v in c['new_answer_alias']}))
    answer={}
    for tag,rows in preds.items():
        base='free' if tag.endswith('_ctrl') else 'locked'
        methods={}
        for key in rows[0][1]:
            stat=Counter();buckets=Counter();cross=Counter();before=Counter();same=Counter();cover=Counter()
            for i,methods_i in rows:
                v,name,reason=methods_i[key]
                ref,canonical,alias=labels[i]
                u=methods_i[base][0]
                y=normal(name or '')
                a0=bool(y) and y==canonical
                b=bool(y) and y in alias
                cross['%d%d%d'%(v==ref,a0,b)]+=1
                buckets[reason]+=1
                stat['answered']+=v is not None
                stat['id_correct']+=v==ref
                stat['string_correct']+=a0 or b
                stat['wrong_id']+=v is not None and v!=ref
                stat['gained_id']+=u!=ref and v==ref
                stat['lost_id']+=u==ref and v!=ref
                if u is None:
                    if v is not None:
                        before['correct' if v==ref else 'wrong']+=1
                        before[methods_i[base][2]+'_filled']+=1
                elif v is None:before['dropped_correct' if u==ref else 'dropped_wrong']+=1
                elif u!=v:before['substituted']+=1
                same[i]+=int(v==ref);cover[i]+=int(v is not None)
            counts=Counter(same.values());checks=Counter(cover.values())
            stat['total']=len(rows)
            stat['id_any']=sum(v for k,v in counts.items() if k)
            stat['id_all']=counts[len(rows)//2400]
            stat['all_attempted']=checks[len(rows)//2400]
            methods[key]=dict(**stat,partition=dict(buckets),id_main_alias=dict(cross),
                              movement=dict(before))
        answer[tag]=methods
    return answer

def main(base,wide,old,new,scripts):
    a,d,u,E,rows=load(base,wide,old,new,scripts)
    before,preds,support=predict(a,d,u,E,old,new,scripts,wide)
    scores=grade(preds,a)
    return dict(pins=PINS,before=before,grades=scores,control_alignment=alignment(preds,a,support))

if __name__=='__main__':
    try:out=main(*map(Path,sys.argv[1:]))
    except Exception as exc:
        t=exc.__traceback__;loc=[]
        while t:
            loc.append((Path(t.tb_frame.f_code.co_filename).name,t.tb_lineno));t=t.tb_next
        print(json.dumps(dict(error=type(exc).__name__,locations=loc)),file=sys.stderr)
        raise SystemExit(2) from None
    print(json.dumps(out,separators=(',',':'),sort_keys=True))
