"""Only upper-level categorical errors are returned to the source designer."""
import time,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from art_diag import sources,groups,summary,check,sha
import synth,art_voice
def probe(base,idx,masks,folder,*,show=True):
    model=sources(base)
    rows=groups()[idx]
    zero=None
    results={}
    for m in masks:
        t=time.monotonic()
        draw=lambda y,v:synth.render(y,v)[0] if m==-1 else art_voice.render(y,v,mask=m)[0]
        rec,pred=summary(model,rows,draw,zero)
        if zero is None:zero=pred
        if show:print(m,round(time.monotonic()-t,2),[(v,rec[v]['full'],rec[v]['action'],rec[v]['slots'])for v in pred],flush=True)
        results[m]=rec
        (folder/f'art_eval{idx}_{m}.json').write_text(json.dumps(rec,sort_keys=True,allow_nan=False))
    return results
