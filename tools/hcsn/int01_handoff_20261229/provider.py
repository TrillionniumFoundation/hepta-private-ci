"""One HIA VM process, one 8-lane batch. Only the final write can touch stdout."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys


def require(ok,where):
    if not ok:
        raise ValueError(where)


def digest(data):
    return sha256(data).hexdigest()


def vm(repo,hepta):
    path=repo.resolve()/'tools/hcsn/int01_hiaexec_20261229'
    require(digest((path/'bridge.py').read_bytes())=='1617276bdc71cb54af376b2703eb837c2d70d505af3c41dfb95e348a6f77d658',
            'bridge')
    original=(repo/'research/hcsn_int01_hiaexec_20261229/REPLAY.json').read_bytes()
    require(digest(original)=='136dd9b1506b836247bab850703fecc8a9433b8128d3ac24d36dbcb6b8a9b21c','previous check')
    pins=json.loads(original)
    for name,expected in pins['modules'].items():
        require(digest((hepta/'hepta'/name).read_bytes())==expected,'VM source drift')
    sys.path.insert(0,str(path))
    from bridge import Validation
    v=Validation(repo,hepta)
    require(v.wrapper.sha256==pins['adapter_core'] and v.modules().items()<=pins['modules'].items(),'exact interpreter')
    v.pins=pins['modules']
    return v


def diagnostic(**event):
    print(json.dumps(event,sort_keys=True,separators=(',',':')),file=sys.stderr,flush=True)


def staging(v,request,mode='ok',target=7):
    require(type(request) is bytes and len(request)==320 and 0<=target<8,'frame')
    temporary=bytearray()
    index=0
    stores=[]
    # Observe the count of writes without supplying expected output bytes to the execution.
    def count(code,offset,value):
        frame=sys._getframe(1).f_locals
        if frame['depth']==1 and frame['ins']['op']=='buffer.store.u64.be':
            stores.append(frame['self'].steps)
    mon=sys.monitoring
    key=3
    code=v.rt._Machine.operation.__code__
    evt=mon.events.PY_RETURN
    mon.use_tool_id(key,'local batch write counters')
    mon.register_callback(key,evt,count)
    mon.set_local_events(key,code,evt)
    try:
        for index in range(8):
            stores.clear()
            src=request[40*index:40*(index+1)]
            limits={}
            if index==target:
                if mode.startswith('tick-'):
                    limits={'max_steps':int(mode[5:])}
                elif mode=='heap': limits={'max_heap_bytes':63}
                elif mode=='depth':limits={'max_call_depth':1}
                elif mode in ('alloc1','alloc2'):limits={'allocation_fail_at':int(mode[-1])}
            try:
                r=v.run(src,**limits)
            except (v.rt.HIAProgramTrap,v.rt.HIAProgramBudgetExceeded) as exc:
                diagnostic(end=exc.code,completed=index,staged_bytes=len(temporary),lane_writes=stores,
                           last_live_bytes=exc.report['resources']['live_bytes'])
                return None
            res=r['resources']
            values=r['values']
            require(r['status']=='returned' and r['program_sha256']==v.wrapper.sha256 and
                    res['owners_created']==res['owners_dropped']==res['allocations']==res['frees']==2 and
                    res['loans_started']==res['loans_ended']==3 and not any(res[k] for k in res if k.startswith('live_')),
                    'VM completion or cleanup')
            require(len(values)==65 and bytes(values[1:41])==src,'incomplete return or modified input')
            if values[0]!=0:
                diagnostic(end='status-'+str(values[0]),completed=index,staged_bytes=len(temporary),
                           lane_writes=stores,last_live_bytes=res['live_bytes'])
                return None
            require(r['steps']==9877 and stores==[9802,9804,9806],'path')
            temporary.extend(values[41:])
            if mode=='abort-stage' and index==target:
                diagnostic(end='abort-stage',completed=index+1,staged_bytes=len(temporary),lane_writes=stores)
                os._exit(20)
        require(v.modules()==v.pins,'runtime module identity')
        require(len(temporary)==192,'complete batch')
        return bytes(temporary)
    finally:
        mon.set_local_events(key,code,0)
        mon.register_callback(key,evt,None)
        mon.free_tool_id(key)
        temporary.clear()


def run(repo,hepta,mode,target):
    request=sys.stdin.buffer.read(321)
    v=vm(repo,hepta)
    result=staging(v,request,mode,target)
    if result is None:
        return 10
    if mode in ('abort-wire','abort-exit'):
        amount=81 if mode=='abort-wire' else 192
        sys.stdout.buffer.write(result[:amount])
        sys.stdout.buffer.flush()
        diagnostic(end=mode,completed=8,staged_bytes=192,lane_writes=[])
        os._exit(21 if amount==81 else 22)
    require(mode=='ok','fault did not trigger')
    require(sys.stdout.buffer.write(result)==192,'write')
    sys.stdout.buffer.flush()
    diagnostic(end='ok',completed=8,staged_bytes=192,lane_writes=[])
    return 0


if __name__=='__main__':
    sys.exit(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],int(sys.argv[4])))
