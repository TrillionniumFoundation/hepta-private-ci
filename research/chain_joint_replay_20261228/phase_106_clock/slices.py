from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import *
def inspect():
    src=json.loads((D/'source.json').read_bytes())
    cuts={'store/growth.rs':[(257,259),(298,325)],'store.rs':[(1807,1828),(2302,2311),(6834,6847),(6858,6911)],
        'store/growth/confirmation.rs':[(25,45),(67,89),(122,150),(170,177),(191,225)],
        'store/growth/recovery.rs':[(738,741),(769,788),(827,841)]}
    out={}
    for path,ranges in cuts.items():
        f=N/path;k=str(f.relative_to(S))
        need(src['registered'][k]['sha256']==digest(f),'pinned path')
        lines=f.read_text().splitlines()
        out[path]=[[a,b,lines[a-1:b]]for a,b in ranges]
    save('ranges.json',out);print(digest(D/'ranges.json'),flush=True)
if __name__=='__main__':inspect()
