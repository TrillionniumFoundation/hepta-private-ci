"""Independent quantitative checks of the integer optical cell and its perturbation radius."""
from pathlib import Path
import hashlib,json
from collections import Counter
import receipt_hia as h
import receipt_view as v
from visible_calc import export_case
import fitz

HERE=Path(__file__).resolve().parent

def worst(x,i,table,t):
    # For each possible competing class, maximize own cost minus its cost on the box.
    ref=table[i]
    own=sum(max((a+w-t)**2,(a+w+t)**2) for a,w in zip(x,[-h.Q*m for m in ref],strict=True))
    losses=[]
    for j,p in enumerate(table):
        if i==j:
            continue
        losses.append(sum(max((u-h.Q*m)**2-(u-h.Q*n)**2 for u in (a-t,a+t))
                for a,m,n in zip(x,ref,p,strict=True)))
    return own<=h.RAD and max(losses)<=-h.GAP

def verify():
    data=(HERE/'receipt_physical.json').read_bytes()
    h.ensure(hashlib.sha256(data).hexdigest()==v.PIN,'physical source')
    b=json.loads(data)
    t=v.table(b,'edited')
    h.ensure([[46+i,151+j,m] for i,r in enumerate(t) for j,m in enumerate(r) if m]
             ==b['coordinates'],'footprint')
    f=v.table(b,'flipped')
    h.ensure(f==(t[2],t[1],t[0])+t[3:] and not any(map(any,v.table(b,'blank'))),'ablations')
    h.ensure(len({b[k]['full'] for k in ('blank','flipped','edited')})==3,'interventions')
    saved=json.loads((HERE/'receipt_view.json').read_bytes())
    h.ensure(saved['physical']==v.PIN and saved['traps']==32,'link')
    vectors=Counter()
    for case in ('synthetic','next'):
        with export_case(case,HERE) as (pdf,layout),fitz.open(pdf) as doc:
            for z in (4,2,6):
                for row in v.observations(doc[0],layout['cells'],z):
                    for cell in row:
                        vectors.update(x for x in cell if type(x)==tuple)
    hist=Counter()
    for x,n in vectors.items():
        i,_,_=h.reference(x,t)
        h.ensure(i!=11,'uncertified rejects')
        radius=h.radius(x,t,i)
        h.ensure(radius>=0 and worst(x,i,t,radius) and not worst(x,i,t,radius+1),
                 'maximal sufficient box')
        hist[radius]+=n
    h.ensure([list(l) for l in sorted(hist.items())]==saved['arm']['edited']['integer_radii'],
             'observations')
    h.ensure(saved['distinct_vectors']==len(vectors) and saved['glyphs']==vectors.total(),'symmetry')
    for case,n,success in [('synthetic',4,24),('next',10,60)]:
        for z in ('2','4','6'):
            for arm in ('edited','blank','flipped'):
                d=saved['arm'][arm]['scores'][case+z]
                h.ensure(sum(d['field'].values())==success and sum(d['row'].values())==n,'count')
                h.ensure(d['row']['correct']==(n if arm=='edited' else 0),'necessity')
                h.ensure((d['different_from_float']==0)==(arm=='edited'),'floating agreement')
    return dict(vectors=len(vectors),frequency=vectors.total(),min_integer_radius=min(hist),
                max_integer_radius=max(hist),units_per_feature=h.Q,above_next=at_least(hist,64),
                fixed_segmentation_only=True,authority=False)

def at_least(hist,bound):
    return sum(n for k,n in hist.items() if k>=bound)

if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True))
