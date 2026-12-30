"""Check that the independently compiled native search reproduces the Python TRAIN digest."""
import sys,json
from pathlib import Path
from hashlib import sha256
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME))
import landing_hia,landing_train,landing as L
def run(src,folder,deps):
    base=json.loads((HOME/'landing_train.json').read_text())
    with landing_hia.native(deps)as(info,engine):
        counts={m:0 for m in L.MODES}
        g,pins=landing_train.references(src)
        assert base['sources']==pins
        wm=landing_train.wm
        seq=[r for kind in wm.TYPES for r in wm.group_rows(Path(folder),kind,'train')]
        ref,s=landing_train.draft(seq,g,None)
        assert s['commands']==base['info']['field']['commands']
        checked={}
        for mode in L.MODES:
            def cross(p,axes,boxes):
                sol=engine(p,axes,boxes)
                assert sol==L.fallback(p,axes,boxes)
                counts[mode]+=1
                return sol
            guesses,rec=landing_train.draft(seq,g,mode,ref,engine=cross)
            assert rec['commands']==base['info'][mode]['commands']
            assert rec['status']==base['info'][mode]['status']
            checked[mode]=rec['commands']
    return dict(native=info,split='train',native_queries=counts,exact_digests=checked,
                baseline=sha256((HOME/'landing_train.json').read_bytes()).hexdigest())
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))

