"""Replay sealed public Q24 role outputs. No upstream code or customer data."""
import base64
import hashlib
from itertools import combinations
import json
import struct
import zlib
from cases import (HEADS, ROLES, TICK, counts, limits, replace, retry_results, role_results)
from native import Q, EPS

SIZES = ('0.1B','0.5B','1B')
PREFIX = 'research/hcsn_role_contract_20261228/'
PINS = {
    PREFIX+'inputs.jsonl':'6aa2ff1ecc1a3597e00b590ba6b7a9e2a58d14ca9c9ef3a0ec2f19a903a56918',
    PREFIX+'logits.jsonl':'5af93551852d1e862d148b86fa30220f03fcc268a8c0c384c39990e29b96b268',
    PREFIX+'rust.jsonl':'12effc18ca95b087d09285e85fb015ab408c8b6ba90658b67798d4eca550d177',
    'research/hcsn_rust_consume_20261228/forward.jsonl':'77cda91e0c0d427af715c8cde06e0abbf47c1fe48b2d4319d8ee59d5cd3d545e',
    'tools/hcsn/role_contract_20261228/role.rs':'1ab9e8de7e787d899bd642177c410e49c345dd33796e3311a3505e7b843b327a',
}


def digest(x):
    return hashlib.sha256(x).digest()


def decode(data,n):
    z = zlib.decompressobj()
    out = z.decompress(base64.b64decode(data, validate=True),n+1)
    assert len(out)==n and z.eof and not z.unused_data
    return out


def inputs(base):
    sets = []
    for f,pin in PINS.items():
        p = base/f
        assert p.resolve()==p and p.stat().st_size<1<<20
        b = p.read_bytes()
        assert digest(b).hex()==pin
        if f.endswith('.jsonl'):
            values = list(map(json.loads,b.splitlines()))
            assert len(values)==3 and {x['size'] for x in values}==set(SIZES)
            sets.append({x['size']:x for x in values})
    for size in SIZES:
        packet,record,chain,run = [x[size] for x in sets]
        src = decode(packet['payload'],4864)
        assert digest(src).hex()==packet['sha256']
        assert src[:96]==b''.join(bytes.fromhex(record[k]) for k in ('weight','output','inputs'))
        assert run['passed'] and record['weight']==run['weight_sha256']
        assert all(record[k]==run[k] for k in ('output','inputs'))
        rows = list(struct.iter_unpack('<37q',src[128:]))
        raw = decode(record['raw'],16*28*8)
        assert raw==b''.join(struct.pack('<28q',*r[:28]) for r in rows)
        assert digest(raw).hex()==record['logit_sha256']
        assert [r[-1] for r in rows]==run['decisions']
        for t,r in enumerate(rows):
            assert tuple((3*t+7*i)%17*TICK for i in range(4))==r[28:32]
            assert tuple(int(t%7!=0 and (t+i)%3!=0) for i in range(4))==r[32:36]
        yield size,src[:128],rows,chain['lines']


def receipt(header,rows,lines,outputs):
    ids = [bytes.fromhex(s.split()[1]) for s in lines if s.startswith('definition ')]
    assert len(set(ids))==len(ids)==11 and all(len(k)==32 for k in ids)
    links = []
    link = digest(header)
    for t,(row,out) in enumerate(zip(rows,outputs,strict=True)):
        assert row[36]==out[16]
        # Recreate the Rust message with the newly computed decision.
        link = digest(link+struct.pack('<Q37q',t,*row[:36],out[16]))
        for n in range(10):
            link = digest(link+ids[n]+struct.pack('<4q',*out[n*4:(n+1)*4]))
        link = digest(ids[10]+link)
        links.append(link)
    choices = [out[16] for out in outputs]
    assert lines[-1]==f'events 16 outputs 176 rejected 77 wire 1 link {link.hex()} choices {choices}'
    return links


def interventions(model, rows, y):
    effects = {}
    for h,name in enumerate(HEADS):
        nulled = [x[:4*h]+(0,)*4+x[4*h+4:] for x in rows]
        z = role_results(model,nulled)
        diff = [sum(v[4*i:4*i+4]!=w[4*i:4*i+4] for v,w in zip(y,z)) for i in range(10)]
        effects[name] = {k:v for k,v in zip(ROLES,diff) if v}
    flipped = [x[:28]+tuple(Q-c for c in x[28:32])+x[32:36] for x in rows]
    assert y==role_results(model,flipped)
    return dict(zero_one_field=effects,
                complementary_fees_changed_lanes=sum(v!=w for x,z in zip(rows,flipped)
                                                      for v,w in zip(x,z)),
                complementary_fees_unchanged_numeric_role_vectors=10*len(y))


def permitted(rows, results):
    table = {}
    for t,(x,y) in enumerate(zip(rows,results,strict=True)):
        for i in range(4):
            for k in range(4):
                if i==k or not x[32+i] or not x[32+k]:
                    continue
                q,r = y[8+i],y[8+k]
                assert 0<=q<=Q and 0<=r<=Q and x[28+i]%TICK==x[28+k]%TICK==0
                # After removing every candidate except k, do ACT and VERIFY clear EPS?
                ready = int(y[20+k]>EPS and y[32+k]>EPS)
                selected = int(y[16]==i+1)
                # Neither an observed A failure nor law evidence is supplied on this trace.
                table[t,i+1,k+1] = (q,r,max(0,q+r-Q),min(q,r),x[28+i]//TICK,
                                     x[28+k]//TICK,16,1,1,selected,0,ready,0)
    return table


def with_joint(row,j):
    return row[:2]+(j,j)+row[4:]


def panel(model, table):
    x = list(table.values())
    y = retry_results(model,x)
    assert len(x)==58 and not any(z[1] for z in y)
    selected = [z for a,z in zip(x,y) if a[9]]
    prequalified = [z for a,z in zip(x,y) if a[9] and a[11]]
    reversed_fees = [a[:4]+(16-a[4],16-a[5])+a[6:] for a in x]
    fee_effect = retry_results(model,reversed_fees)
    # A changed second fee alone, with the first expense and evidence held fixed.
    second_only = retry_results(model,[replace(a,5,16-a[5]) for a in x])
    by_price = retry_results(model,[replace(a,5,0) for a in x])
    paid_defer = [a for a,z in zip(x,y) if z[0]==-1]
    extremes = [with_joint(a,j) for a in paid_defer for j in (a[2]+1,a[3]-1)]
    yy = retry_results(model,extremes)
    flips = [a for i,a in enumerate(paid_defer) if yy[2*i][0]==1 and yy[2*i+1][0]==0]
    # Swap in only the hypothetical failure flag, still requiring provenance.
    no_source = retry_results(model,[replace(a,10,1) for a in extremes])
    known_world = retry_results(model,[replace(replace(a,10,1),12,1) for a in extremes])
    assert not any(z[1] for z in no_source)
    return dict(pairs=len(x),decisions=counts(y),first_selected=counts(selected),
                first_selected_second_positive=counts(prequalified),
                near_extreme_opposites=len(flips),selected_opposites=sum(a[9] for a in flips),
                selected_ready_opposites=sum(a[9] and a[11] for a in flips),
                reversed_fees_changes=sum(a[0]!=b[0] for a,b in zip(y,fee_effect)),
                reversed_second_changes=sum(a[0]!=b[0] for a,b in zip(y,second_only)),
                second_free_changes=sum(a[0]!=b[0] for a,b in zip(y,by_price)),
                archive_offers=sum(z[1] for z in y),synthetic_extreme_cases=len(extremes),
                simulated_failure_unbound_offers=sum(z[1] for z in no_source),
                simulated_failure_explicit_law_offers=sum(z[1] for z in known_world))


def differences(y,z,p,q):
    out = {}
    for i,role in enumerate(ROLES[:-1]):
        pairs = [(u,v) for a,b in zip(y,z) for u,v in zip(a[4*i:4*i+4],b[4*i:4*i+4])]
        out[role] = dict(changed_words=sum(u!=v for u,v in pairs),
                         max_abs_ticks=max(abs(u-v) for u,v in pairs))
    out['Communication'] = dict(changed_links=sum(a!=b for a,b in zip(p,q)))
    return out


def size_flip(model,a,b):
    # Sweep all integer joint masses analytically. The two sizes share one joint j.
    # For each direction, intersect the strict-retry interval and the stop interval.
    assert list(a)==list(b)
    x,y = list(a.values()),list(b.values())
    ys = retry_results(model,x)
    zs = retry_results(model,y)
    seen = []
    for key in a:
        r1,r2 = a[key],b[key]
        assert r1[4:]==r2[4:]
        spent,t,budget,reserve = r1[4:8]
        if spent+t+reserve>budget:
            continue
        lo,hi = max(r1[2],r2[2])+1,min(r1[3],r2[3])-1
        assert lo<=hi
        low_limit,high_limit = limits(t)
        for direction,(u,v) in enumerate(((r1,r2),(r2,r1))):
            # D>0 on this panel. All four cells in both joint tables must stay positive.
            assert u[0]<Q and v[0]<Q
            def span(error):
                # Strict positivity must hold for every q,r in both Q24 boxes.
                # For u the minimum advantage is reached at q-e, r-e.
                # For v the maximum advantage is reached at q+e, r+e.
                left = max(max(0,u[0]+u[1]+2*error-Q,v[0]+v[1]+2*error-Q)+1,
                           v[1]+error-low_limit*(Q-v[0]-error)//Q)
                right = min(min(*u[:2],*v[:2])-error-1,
                            u[1]-error-high_limit*(Q-u[0]+error)//Q-1)
                return left,right
            left,right = span(0)
            if right<left:
                continue
            j = (left+right)//2
            samples = [with_joint(w,k) for k in [left,j,right] for w in (u,v)]
            probe = retry_results(model,samples)
            assert [z[0] for z in probe]==[1,0]*3
            # span is nested as the error grows. Solve for the largest uniform box
            # with any common integer j, including both near-feasibility boundaries.
            lower,upper = 0,Q
            while upper>lower+1:
                mid = (lower+upper)//2
                ll,rr = span(mid)
                if ll<=rr:
                    lower = mid
                else:
                    upper = mid
            ll,rr = span(lower)
            al,ar = span(upper)
            assert ll<=rr and al>ar
            corners = [(w[0]+dr,w[1]+ds,k,k)+w[4:] for k in (ll,rr) for w in (u,v)
                       for dr in (-lower,lower) for ds in (-lower,lower)]
            assert [t[0] for t in retry_results(model,corners)]==([1]*4+[0]*4)*2
            seen.append(dict(event=key[0],first=key[1],second=key[2],which_retries=direction,
                            joint_low=left,joint_high=right,joint_test=j,
                            selected=u[9],ready=u[11],box_radius=lower,
                            retry_qr=u[:2],stop_qr=v[:2],fee=t,
                            pessimistic=probe[2][2],optimistic=probe[3][3]))
    assert len(set((w['event'],w['first'],w['second']) for w in seen))==len(seen)
    # Maximum legal separation instead of selecting an isolated point by test labels.
    best = max(seen,key=lambda w:(w['selected']*w['ready'],w['joint_high']-w['joint_low']),
               default=None)
    return dict(marginals_only_changed=sum(r[0]!=s[0] for r,s in zip(ys,zs)),
                pairs_with_common_joint_flip=len(seen),selected=sum(w['selected'] for w in seen),
                selected_ready=sum(w['selected']*w['ready'] for w in seen),
                EPS_box_certified=sum(w['box_radius']>=EPS for w in seen),
                max_uniform_radius=max((w['box_radius'] for w in seen),default=None),
                selected_ready_max_radius=max((w['box_radius'] for w in seen
                                      if w['selected'] and w['ready']),default=None),
                example=best)


def replay(model,base):
    by_size,owned,pairs = {},{},{}
    for size,header,archived,lines in inputs(base):
        x = [r[:36] for r in archived]
        y = role_results(model,x)
        links = receipt(header,archived,lines,y)
        owned[size] = y,links
        pairs[size] = permitted(x,y)
        result = dict(events=len(y),native_vectors=10*len(y),host_links=len(links),
                      choices=[r[16] for r in y],chain=links[-1].hex(),
                      weight_sha256=header[:32].hex(),output_sha256=header[32:64].hex(),
                      inputs_sha256=header[64:96].hex(),counterfactuals=interventions(model,x,y),
                      conditional=panel(model,pairs[size]))
        by_size[size]=result
    assert len({v['weight_sha256'] for v in by_size.values()})==3
    assert len({v['inputs_sha256'] for v in by_size.values()})==1
    comparisons = {}
    for i,j in combinations(SIZES,2):
        y,p = owned[i]
        z,q = owned[j]
        comparisons[i+' vs '+j] = dict(roles=differences(y,z,p,q),
                                       common_joint=size_flip(model,pairs[i],pairs[j]))
    return dict(by_size=by_size,comparison=comparisons)
