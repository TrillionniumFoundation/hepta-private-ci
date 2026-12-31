"""Descriptive literal overlap by window length. Never imported into prediction or evaluation."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
R=D.parent/'joint_context_rank'
sys.path.insert(0,str(R))
from repeats import segments,emit
def check(work):
    origin=segments(R.parent/'joint_context_return','REGISTER.json',work/'context_return/new')
    early=segments(R,'REGISTER.json',work/'joint_context_rank/new')
    extra=segments(R,'FOLLOWUP_REGISTER.json',work/'joint_context_rank/new')
    held=segments(D,'REGISTER.json',work/'joint_context_projection/new')
    result={}
    for k in [9,16,64]:
        seen=set()
        for book in origin+early+extra:
            seen.update(emit(book,k))
        collection=set()
        rows=[]
        for parts in held:
            windows=list(emit(parts,k))
            rows.append([len(windows),sum(x in seen for x in windows),sum(x in collection for x in windows)])
            collection.update(windows)
        result[str(k)]=rows
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True,indent=1))
