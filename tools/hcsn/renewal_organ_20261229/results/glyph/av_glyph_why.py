"""Post-hoc decomposition of the unchanged legacy joint threshold."""
import os,sys,json
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_glyph_eval as test
import av_media_read as read
import av_media_emit as old
import av_glyph_emit as new
import numpy as np
def measure(samples,cal):
    passed=[[],[]];scores=[[],[]];gaps=[[],[]];hits=[[],[]]
    for i,x in enumerate(samples):
        for j,z in enumerate((read.normalize(read.ink(x)),test.crop_glyph(x))):
            pred,s,g=read.closest(cal[j],z)
            scores[j].append(s);gaps[j].append(g)
            passed[j].append(bool(pred==i and s>.87 and g>.015))
            hits[j].append(pred==i)
    def summarize(j):
        return dict(accepted=sum(passed[j]),nearest=sum(hits[j]),
            score_passed=sum(s>.87 for s in scores[j]),gap_passed=sum(g>.015 for g in gaps[j]),
            scores=np.round(scores[j],5).tolist(),margins=np.round(gaps[j],5).tolist())
    return dict(garments=summarize(0),digits=summarize(1),factorized_pairs=sum(passed[0])*sum(passed[1]))
def run(root,elf):
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    h=CarryNative(elf)
    v=new.Wardrobe(h)
    oldicons=old.icon_set()
    oldbank=read.visual_bank(oldicons)
    newbank=test.bank(v)
    controls=[np.asarray(old.picture(oldicons,j,j))for j in range(10)]
    subject=[np.asarray(v.make(j,j))for j in range(10)]
    return dict(new_to_old=measure(subject,oldbank),old_to_new=measure(controls,newbank),
             old_control=measure(controls,oldbank),new_control=measure(subject,newbank),q38=h.calls)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
