"""Finite-domain checks for the JoinRun V9 update and scoring primitives."""
from pathlib import Path
import sys,json,itertools
sys.path.insert(0,str(Path(__file__).resolve().parent))
import joinrun_vm as j

def run():
    update,score,log=j.build()
    from meta_physical import SOURCE,need
    def reject(fn,*args):
        try:fn(*args)
        except Exception as exc:
            need(getattr(exc,'code',None)=='bounds','unexpected error')
        else:raise ValueError('not rejected')
    for i,limit in enumerate([255,255,1,1]):
        for bad in (-1,limit+1):
            v=[1]*4
            v[i]=bad
            reject(update,*v)
            if i<2:reject(score,*v[:2])
    for s,f in itertools.product([0,1,2,17,126,127,128,254,255],repeat=2):
        need(score(s,f)==[s+1,s+f+2],'score')
        for y,g in itertools.product([0,1],repeat=2):
            v=[s+y*g,f+(1-y)*g]
            if max(v)>255:reject(update,s,f,y,g)
            else:need(update(s,f,y,g)==v,'reward')
    SOURCE.check()
    return log
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,separators=(',',':')))
