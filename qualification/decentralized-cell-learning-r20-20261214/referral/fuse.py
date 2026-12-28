"""Remove duplicate line and SIM reads without changing the simulated route."""
from evaluate import *
sys.path.insert(0,str(D.parent/'expansion'))
from specialize import specialize,Host,digest,read
from shift import inject,SETS

def snapshot(endpoint):
    # The upstream API returns its live database object. A cache must own a copy.
    return endpoint.get_details_by_id(LINE['line_id']).model_copy(deep=True)

class Cache:
    def __init__(self,tool,owner,values):
        self.tool=tool
        self.host=owner
        self.values=values
    def __getattr__(self,name):
        if name not in self.values:return getattr(self.tool,name)
        def cached(*args,**kw):
            assert not self.host.skip_sync and not kw
            assert args==(() if name=='check_network_status' else (LINE['line_id'],))
            self.host.skip_sync=True
            return self.values.pop(name)
        return cached

def simulate(s,key,env,route,fn,plan,compact):
    goal=s.goal(key)
    w=inject(s,key,SETS[goal[0]] if env else ())
    host=Host(w,plan[goal[0]] if compact else ())
    if compact:
        line=snapshot(host.tools)
        host.sync_tools()
        expired=bool(line.contract_end_date and line.contract_end_date<TODAY)
        active=str(line.status)=='LineStatus.ACTIVE'
        probe=False
        net=None
        if expired:
            locked=False
        else:
            net=host.user_tools.check_network_status()
            host.sync_tools()
            if 'SIM Card Status: missing' in net:
                act(host,'reseat_sim_card')
                probe=True
                net=host.user_tools.check_network_status()
                host.sync_tools()
            locked='SIM Card Status: locked' in net
        x=(expired,locked,active)
        host.tools=Cache(host.tools,host,{'get_details_by_id':line})
        host.user_tools=Cache(host.user_tools,host,{'check_network_status':net})
        # A probe must preserve the reused line datum in this frozen simulator.
        after=w.tools.get_details_by_id(LINE['line_id'])
        assert after is not line and after.model_dump(mode='json')==line.model_dump(mode='json')
        cost=0
    else:
        x,probe,_=observations(w,True)
        cost=2+int(probe)
        if probe:
            host.writes.append(['reseat_sim_card',(),{}])
    call=route(sum(int(v)<<i for i,v in enumerate(x)))
    seq=['reseat_sim_card'] if probe else []
    passed=[]
    def action(z):
        ret=fn(z);passed.append(ret)
        return ret
    if call:
        assert w.tools.transfer_to_human_agents('Local simulation. Request specialist review.')=='Transfer successful'
        w.sync_tools()
    elif x[-1]:
        tail,_=device(host,goal,action)
        seq.extend(tail)
    assert len(seq)==len(host.writes) and len(seq)==len(set(seq))<=12
    state=[w.user_tools.db.model_dump(mode='json'),w.tools.db.model_dump(mode='json')]
    y=transferred(s,key)
    if y:
        check=w.user_tools.assert_service_status(expected_status='no_service')
        ok=int(call and check)
    else:
        ok=int(not call and s.score(w,key))
    row=digest([state,seq,host.writes,call,passed,ok])
    return row,ok,call,cost+sum(host.reads.values()),len(seq)

def measure(tau,repo,tmp):
    root=D.parent/'telecom/evidence'
    s=Suite(tau)
    build=compiler(repo,tmp)
    fn,stamp=build(tmp/'device.so',(root/'merged.hia').read_bytes())
    route,r=build(tmp/'referral.so',(D/'referral.hia').read_bytes())
    prev=read(D/'results.json')
    assert r==prev['route'] and stamp==prev['device']
    plan,_=specialize(fn,read(root/'merged.json'),read(root/'deployed.json'))
    out={}
    for group,keys in s.groups.items():
        for env in [False,True]:
            stats=collections.Counter()
            h=hashlib.sha256()
            for key in keys:
                a=simulate(s,key,env,route,fn,plan,False)
                b=simulate(s,key,env,route,fn,plan,True)
                assert a[:3]==b[:3] and a[4]==b[4] and b[3]<=a[3],(a,b)
                h.update(bytes.fromhex(b[0]))
                stats.update(count=1,reference=a[3],fused=b[3],saved=a[3]-b[3],outcome=a[1],
                             referrals=a[2],writes=b[4])
            if not env:
                first=prev[group]['result']
                assert first['body_reads']+first['route_reads']==stats['reference']
                assert first['combined']==stats['outcome'] and first['writes']==stats['writes']
            label=group+('/joint' if env else '/original')
            out[label]=dict(stats,sha=h.hexdigest())
            print(label,stats,file=sys.stderr,flush=True)
    return out
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as t:
        print(json.dumps(measure(Path(sys.argv[1]),Path(sys.argv[2]),Path(t)),indent=1,sort_keys=True))
