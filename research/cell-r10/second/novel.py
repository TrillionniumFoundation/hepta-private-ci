"""Keep the first mixed classifier and old batch fixed. Replace only the unsupported intents."""
from mixed import *
FRESH=set('plug_type travel_notification international_visa travel_alert vaccines lost_luggage book_hotel carry_on car_rental food_last'.split())

def run_novel(cl,repo):
    assert len(FRESH)==10 and not FRESH&UNSUPPORTED
    train,fit,cal,past,today=assemble(cl,repo)
    all_rows=read(cl,'train',True)+read(cl,'val',True)
    alt=[(s,k) for k in sorted(FRESH) for s in sorted([s for s,c in all_rows if c==k],key=fresh)[:100]]
    assert len(alt)==1000 and len(set(s for s,k in alt))==1000
    assert not {s for s,k in alt}&{s for s,k in train+fit+cal+past+today}
    hist=[s for s,c in past]
    base=json.loads((DIR/'mixed.json').read_text())
    indices=list(csv.DictReader((DIR/'mixed_positions.csv').read_text().splitlines()))
    te=[s for s,k in today+alt]
    y=np.asarray([k for s,k in today]);other=np.asarray([k for s,k in alt])
    out={}
    for k in ('cold','cover','risk'):
        query=[] if k=='cold'else [int(t[k])for t in indices]
        x,d=learn_updates(hist,query,Purchase([c=='oos'for s,c in past]))
        automatic,guarded,_=gates(model(train+x,fit+d,cal,te))
        for name,q in [('global',automatic),('mondrian',guarded)]:
            tag=k+'_'+name
            prev=base['policies'][tag]
            a,b=q[:len(y)],q[len(y):]
            counts=Counter(y[a])
            wrong={str(t):m for t,m in counts.items()if t!='oos'and m>3}
            assert prev['known_false']==sum(m for t,m in counts.items()if t!='oos')
            assert prev['missed']==1000-counts['oos'] and prev['violations']==wrong
            miss={str(t):int(((other==t)&~b).sum())for t in sorted(FRESH)}
            out[tag]=dict(missed=sum(miss.values()),by_intent=miss,
                pass_empirical=sum(miss.values())<=248 and not wrong,
                history_labels=len(query),new_queries=0)
    return json.dumps(out,indent=2,sort_keys=True)+'\n'
if __name__=='__main__':
    raw=run_novel(*sys.argv[1:3])
    file=DIR/'novel.json'
    if '--init' in sys.argv and not file.exists():
        file.write_text(raw)
    else:
        assert file.read_text()==raw
    for k,r in json.loads(raw).items():
        print(k,r['missed'],r['pass_empirical'])
