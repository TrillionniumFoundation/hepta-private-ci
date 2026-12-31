"""Additional diagnostic for value-dependent prefixes and a value-free prompt.

The prompt never asks the renderer for a number. Pulling the actual number
requires a separate explicit announcement while the original session is live.
"""
from hashlib import sha256
from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sample import Portable
from projection import require
from delivery import CHUNK,Frames,current,announcement
from measure import TEST


def prompt(source,ticket,version,voice):
    with source.lock:
        require(type(version) is int and version>0 and source.rev==version)
        require(ticket is not None and ticket is source.ticket)
        require(source.state=='hypothesis' and type(source.digit) is int and 0<=source.digit<=9)
        sig=(version,ticket,source.state,source.digit)
    # Do not synthesize the whole number to provide only its prefix.
    data=voice.render([voice.bank.route[0]]).tobytes()
    with source.lock:
        require(current(source,sig))
        return Frames(source,sig,data)


def prefix_probe(audio):
    m=min(map(len,audio))
    x=np.stack([v[:m] for v in audio])
    where=np.flatnonzero(np.max(x,axis=0)!=np.min(x,axis=0))
    counts=[len({v[:k*CHUNK].tobytes() for v in audio}) for k in range(1,m//CHUNK+1)]
    return dict(all_different_by_frame=(1+counts.index(len(x)) if len(x) in counts else None),
                first_different_sample=(int(where[0]) if len(where) else None),
                distinct_counts=counts,distinct_lengths=len(set(map(len,audio))))


def run():
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'joint_confirm_voice'))
    from combine import Session
    class Fixture:
        def read(self,a,b):return a if a==b else -1
    s=Session(Fixture())
    q=Portable()
    wait=q.render([q.bank.route[0]])
    plain=[]
    prompts=[]
    for i in range(10):
        t=s.begin()
        s.offer((t,i),(t,i))
        raw=b''.join(prompt(s,t,s.rev,q))
        require(raw==wait.tobytes())
        prompts.append(np.frombuffer(raw,'<i2'))
        old=b''.join(announcement(s,t,s.rev,q))
        plain.append(np.frombuffer(old,'<i2'))
        f=prompt(s,t,s.rev,q)
        next(f)
        s.withdraw(t)
        require(not list(f))
        try:announcement(s,t,s.rev,q)
        except ValueError:pass
        else:raise AssertionError
    multiple=[q.render(q.bank.indices('hypothesis',w)) for w in TEST]
    return dict(plain_single=prefix_probe(plain),plain_deck=prefix_probe(multiple),
        wait_only=prefix_probe(prompts),prompt_samples=len(wait),
        prompt_sha256=sha256(wait.tobytes()).hexdigest(),stale_refused=10)

if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))
