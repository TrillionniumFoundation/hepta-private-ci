"""Public cross-checks of the exact recurrence, event-set intersections and stored totals."""
from daily import FEES,Q,np,HERE,Path,FAMILIES,json,sys,study,integer_day,rational_day,evaluate


def fixtures():
    # Exact dyadic payoffs, unknown marks, clipping and ties.
    rng=np.random.default_rng(19129)
    scale=20*32*16**39
    for i in range(64):
        active=np.zeros((10,4),np.int8)
        for hour in active:
            hour[rng.choice(4,2,replace=False)] = rng.integers(-1,2,size=2)
        x=active.ravel()
        k=rng.integers(-512,512,size=(40,2)) / 32.
        k[:,1]=np.abs(k[:,1])
        if i%4: k[rng.choice(40,5,replace=False)] = np.nan
        if not i:
            k[:]=np.nan
            x[:]=0
        marks=[tuple(int(32*v)*(scale//32) for v in row)
               if np.all(np.isfinite(row)) else None for row in k]
        for fee in FEES:
            a=integer_day(x,marks,fee,scale)
            b=rational_day(x,k,fee)
            assert tuple(Q(u,scale) for u in a[:3])==b[:3] and a[3]==b[3]
    # Both dates start a new sequence. Delay changes the day score but
    # has no effect on the sum of hourly values in this fixture.
    x=np.zeros(40,dtype=int)
    x[[0,36]]=1
    y=np.zeros((40,2))
    y[0,0]=-1
    y[36,0]=2
    cash,u,h,gap=rational_day(x,y,Q(0))
    assert cash==h==1 and u==2*Q(15,16)**36-1 and u<0 and gap==0
    # Each window passes six different scenarios. The intersection is empty.
    a=np.zeros((1,6,12,4),dtype=object)
    a[:,:3,:6,:3]=1
    a[:,3:,6:,:3]=1
    count=np.array([3])
    res=evaluate(a,count,0,'day')
    assert res['joint']['full']['best_minimum']==6 and res['joint']['full']['shared_max']==0
    # The first exercise day carries all gains. Deleting it fails.
    a.fill(0)
    a[:,[0,3],:,:3]=1
    res=evaluate(a,count,0,'day')
    assert res['joint']['full']['complete_gains']==3
    assert res['joint']['delete_one']['complete_gains']==0
    a[0,0,:,3]=1
    assert evaluate(a,count,0,'day')['joint']['full']['complete_gains']==0


def public():
    result=json.loads((HERE/'results.json').read_text())
    assert tuple(result)==FAMILIES
    assert sum(x['paths'] for x in result.values())==477
    assert sum(x['endpoint_checks'] for x in result.values())==1906
    assert sum(x['settlement_checks'] for x in result.values())==5892
    for item in result.values():
        assert item['gains']==2181038081
        assert item['max_binary64_difference']<1.e-10
        for key in ('day','hour','cash_only'):
            prior=12
            for test in ('full','delete_one','delete_two'):
                y=item[key]['joint'][test]
                assert y['shared_max']<=y['best_minimum']<=prior
                assert sum(y['histogram'])==item['paths']
                assert y['complete_paths']==y['histogram'][-1]
                assert bool(y['complete_gains'])==bool(y['complete_paths'])
                if key!='cash_only':
                    assert y['complete_gains']==0
                    if test!='full': assert y['best_minimum']==0
                    assert y['best_minimum']<=item['cash_only']['joint'][test]['best_minimum']
                assert max(i for i,v in enumerate(y['histogram']) if v)==y['best_minimum']
                prior=y['best_minimum']
    return result


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    fixtures()
    print('256 integer / rational fixtures and horizon, overlap, deletion and missingness checks passed')
    y=public()
    print('Public totals consistent')
    if len(sys.argv)>1:
        assert y==study(Path(sys.argv[1]))
        print('Exact reconstruction matched')
