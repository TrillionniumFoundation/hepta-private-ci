"""Additional transport scheduling diagnostics. No real microphone, speaker or OS queue."""
from pathlib import Path
import sys,threading,json
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sample import Portable
from delivery import announcement,CHUNK
from projection import require
from hashlib import sha256


def run():
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'joint_confirm_voice'))
    from combine import Session
    q=Portable()
    # Reuse one number across adjacent revisions. Transport only, hold PCM and decoder fixed.
    class Frozen:
        bank=q.bank
        def __init__(self):
            self.cache={tuple(ids):q.render(ids) for ids in ([10,2],[12])}
        def render(self,ids):return self.cache[tuple(ids)]
    v=Frozen()
    class Fixture:
        def read(self,a,b):return a if a==b else -1
    s=Session(Fixture())
    def offered():
        t=s.begin()
        s.offer((t,2),(t,2))
        return t,announcement(s,t,s.rev,v)
    pcm=v.cache[(10,2)].tobytes()
    frames=[pcm[i:i+2*CHUNK]for i in range(0,len(pcm),2*CHUNK)]
    counts=Counter()
    with ThreadPoolExecutor(max_workers=3) as pool:
        for depth in [0,5,16,25,37,len(frames)-1]:
            for j in range(12):
                t,c=offered()
                require([next(c) for _ in range(depth)]==frames[:depth])
                barrier=threading.Barrier(3,timeout=10)
                def release():
                    barrier.wait()
                    return next(c,None)
                def revoke():
                    barrier.wait()
                    return s.withdraw(t)['status']
                left=pool.submit(release)
                right=pool.submit(release)
                withdrawal=pool.submit(revoke)
                require(withdrawal.result()=='withdrawn')
                require(next(c,None) is None)
                chunks=[b for b in [left.result(),right.result()] if b is not None]
                require(Counter(chunks)==Counter(frames[depth:depth+len(chunks)]))
                counts[len(chunks)]+=1
                fresh,valid=offered()
                require(next(c,None) is None and next(valid)==frames[0])
    # If the host takes all bytes in advance, a later withdrawal cannot delete that copy.
    t,c=offered()
    buffered=b''.join(c)
    s.withdraw(t)
    require(buffered==pcm and not list(c))
    return dict(two_pulls_raced_withdrawals=sum(counts.values()),
        distribution_non_deterministic={str(i):counts[i] for i in range(3)},
        post_withdraw_pulls_released=0,queued_samples_unaffected=len(buffered)//2,
        old_audio_remains=sha256(buffered).hexdigest())


if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
