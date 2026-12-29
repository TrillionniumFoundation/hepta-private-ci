"""Exercise finite cache limits against real recorded requests and the original native library."""
from pathlib import Path
import argparse
import json
from cache_job import worker,need,LIBRARY,sha
from replay import stream


def namespace():
    exports={'__name__':'bounded_trial'}
    exec(compile(worker(),'bounded-service','exec'),exports)
    return exports


def rejected(call):
    try:
        call()
    except RuntimeError:
        return True
    raise ValueError('not rejected')


def limits(library):
    api=namespace()
    call,cache_type,fn=api['lane'],api['Cache'],api['load'](library)
    src,raw=stream()
    samples=[]
    for i in range(0,len(raw),512):
        item=(raw[i:i+320],raw[i+320:i+512])
        if item not in samples:
            samples.append(item)
    need(len(samples)==60,'real vectors')
    key,value=samples[0]
    cache=cache_type(30)
    seen=0
    def counted(*args):
        nonlocal seen
        seen+=1
        return fn(*args)
    reject={}
    reject['before_epoch']=rejected(lambda:call(counted,cache,b'D',key))
    reject['excess_capacity']=rejected(lambda:cache_type(31))
    cache.begin(1)
    for _ in range(2):
        need(call(counted,cache,b'D',key)==(value,False),'new evaluation required')
        need(call(counted,cache,b'R',key)==(value,True),'same-generation exact replay')
    need(seen==16,'forced direct')
    reject['invalid_tag']=rejected(lambda:call(counted,cache,b'X',key))
    reject['truncated']=rejected(lambda:call(counted,cache,b'R',key[:-1]))
    bad=key[:24]+bytes(8)+key[32:]
    reject['zero_tau']=rejected(lambda:call(counted,cache,b'R',bad))
    reject['repeated_epoch']=rejected(lambda:cache.begin(1))
    need(seen==16,'no ELF entry on invalid first scalar')
    changes=[]
    for name,offset in [('state',15),('drive',23),('tau',31),('dt',39),('last_lane_state',295)]:
        x=bytearray(key)
        # The first tau is at the upper bound, so decrease it instead of increasing.
        if name=='tau':
            x[24:32]=(int.from_bytes(key[24:32],'big')-1).to_bytes(8,'big')
        else:
            x[offset]^=1
        actual,hit=call(counted,cache,b'R',bytes(x))
        uncached,_=call(fn,cache,b'R',bytes(x))
        need(not hit and actual==uncached and cache.count==2,'whole input key')
        changes.append(name)
    need(seen==56,'five native misses')
    cache.begin(2)
    need(cache.count==cache.cursor==0 and not any(cache.arena),'erasure')
    for _ in range(2):
        need(call(counted,cache,b'R',key)==(value,False) and cache.count==0,'replays cannot populate')
    need(seen==72,'cross-generation miss')
    reject['old_epoch']=rejected(lambda:cache.begin(1))
    reject['third_epoch']=rejected(lambda:cache.begin(3))
    for request,response in samples[:31]:
        need(call(counted,cache,b'D',request)==(response,False),'real direct fill')
    need(cache.count==30 and cache.cursor==1 and len(cache.arena)==15360,'capacity')
    need(call(counted,cache,b'R',key)==(value,False),'first evicted')
    for request,response in samples[1:31]:
        need(call(counted,cache,b'R',request)==(response,True),'other thirty')
    need(seen==328,'native calls')
    # A damaged in-process response must be detected outside the cache.
    query,expected=samples[30]
    cache.arena[320+15]^=1
    stale,hit=call(counted,cache,b'R',query)
    reference,_=call(fn,cache,b'D',query)
    need(hit and stale!=reference==expected and stale[16:24]==reference[16:24],'low-bit negative')
    return dict(artifact=LIBRARY,service=sha(worker()),rejections=reject,mutated_exact_key_misses=changes,
                repeated_decision_calls=16,prior_epoch_replay_misses=2,evictions=1,surviving_vectors=30,
                arena_bytes=len(cache.arena),corrupted_hit_disagrees_with_uncached=True,
                first_projection_unchanged=True,worker_alone_detects_corrupt_hit=False,host_fault_injected=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('library',type=Path)
    print(json.dumps(limits(p.parse_args().library),indent=2))
