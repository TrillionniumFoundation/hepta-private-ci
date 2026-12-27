"""Train and evaluate 15 separate availability patterns. Targets are never masked."""
import media as m
from media import json,sys,np,Path
import timing
from unittest.mock import patch

BASE = m.encode


def restricted(mask):
    if type(mask) is not int or not 1 <= mask <= 15:
        raise ValueError("text, audio, still, motion presence required")
    def encode(data,event):
        words,a,v = data
        if not mask & 1:
            words = [""]*len(words)
        if not mask & 2:
            a = np.zeros_like(a)
        # Input still = frame 0. Motion stream = subsequent four frames.
        img = v[:,:1] if mask & 4 else np.zeros_like(v[:,:1])
        later = v[:,1:] if mask & 8 else np.repeat(img,4,axis=1)
        return BASE((words,a,np.concatenate([img,later],axis=1)),event)
    return encode


def run(base,extra):
    first,_ = m.load_cache(base)
    other,_ = m.load_cache(base,extra)
    d = first[:2] + [first[2],other[2]]
    report = {}
    for event in (True,False):
        table = {}
        for mask in range(1,16):
            # Inject at encoder boundary, before offsets or policy fitting.
            with patch.object(m,"encode",restricted(mask)):
                a,x,p,y,w = m.banks(d,event)
            values,_,_ = m.costs(p,y,w)
            assignments,_,test,_,_ = timing.policies(a,x,p,values)
            separate = np.split(test,[len(first[-1][0])])
            def risk(ids,plan):
                moments = values[ids,assignments[plan][ids]]
                return float(np.log(np.mean([moments[a[ids]==j].mean()
                                 for j in np.unique(a[ids])]))/m.ETA)
            table[str(mask)] = [[risk(ids,k) for k in ("stop","fixed","early","late")] for ids in separate]
        report["event" if event else "plain"] = table
    return report


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),allow_nan=False))
