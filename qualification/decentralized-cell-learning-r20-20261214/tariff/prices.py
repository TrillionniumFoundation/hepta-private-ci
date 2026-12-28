"""Post-hoc exact continuation ranges with already fitted routes held frozen."""
from envelope import *

def advantage(pair,baselines):
    # Exact intersection of all strict halfspaces in nonnegative prices.
    a,b=pair
    lo=Q(0);hi=None;on_left=True
    src_lo='nonnegative';src_hi=None
    for name,(c,d) in baselines.items():
        if b==d:
            if a<=c:return dict(empty=True,dominated_by=name)
            continue
        y=Q(c-a,b-d)
        if b>d and y>=lo:
            lo=y;src_lo=name;on_left=False
        if b<d and (hi is None or y<hi):
            hi=y;src_hi=name
    empty=hi is not None and hi<=lo
    if not empty:
        x=(lo+hi)/2 if hi is not None else lo+1
        assert all(value(pair,x)>value(q,x)for q in baselines.values())
        if on_left:assert all(a>q[0]for q in baselines.values())
    else:assert hi is not None and hi<=lo
    return dict(empty=empty,lower=str(lo),lower_included=on_left,lower_witness=src_lo,
                upper=str(hi)if hi is not None else None,upper_witness=src_hi)

def pool(rows,central):
    return {name+'_'+k:line for name in ('raw','adjusted')
            for k,line in fixed(rows,name=='adjusted',central).items()}

def ipc(row,p):
    # Reprice a frozen policy by varying charge per message in equivalent rows.
    calls=row['n']-row['wsp']
    units=row['units']-128*calls
    return (row['net']*U-p*units,-p*calls)

def run_prices():
    rows={(int(r['price']),r['method']):{k:(v if k in ('method','domain')else int(v))for k,v in r.items()}
        for r in load('totals.csv')if r['domain']=='all'}
    targets=('route','independent','no_history')
    pools={'central':pool(rows,True),'remote':pool(rows,False)}
    baseline={name:(int(value(v,2)),0)for name,v in pools['central'].items()}
    out={}
    for name in targets:
        row=rows[2,name]
        m=ipc(row,2)
        assert value(m,128)==row['paid_numerator']
        frozen=(row['net']*U,-row['units'])
        out[name]=dict(prices_with_row_surcharge_128={k:advantage(frozen,b)for k,b in pools.items()},
                       message_rows_at_price_2=advantage(m,baseline),
                       price_2_gap_to_strongest_local_in_credits=str(Q(value(m,128)-max(x[0]for x in baseline.values()),U)))
    # The performance of each actual learned table versus the corresponding constant policy envelope.
    series=[]
    for p in PRICES:
        z=dict(price=p)
        for scope,b in pools.items():
            label=best(b,p);z[scope+'_winner']=label
            z[scope+'_value']=str(Q(value(b[label],p),U))
            for k in targets:
                z[k+'_minus_'+scope]=str(Q(rows[p,k]['paid_numerator']-value(b[label],p),U))
        series.append(z)
    return (json.dumps(dict(price_2_frozen_rules=out,recalibrated_at_observed_prices=series),
                       sort_keys=True,indent=2)+'\n').encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    raw=run_prices();path=D/'prices.json'
    if sys.argv[1:]==['--write']:path.write_bytes(raw)
    assert path.read_bytes()==raw
    print('Checked exact fixed-rule pricing ranges')
