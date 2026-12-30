"""Full replay of the last adapter, including all 100 video pairs per encoder."""
from pathlib import Path
import os,sys,json,time
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_glyph_eval as trial
import av_glyph_strap as final

def replay(root,elf):
    for prefix in ('av_glyph','av_glyph_pen','av_glyph_slab','av_glyph_strap'):
        info=json.loads((ROOT/(prefix+'_lock.json')).read_bytes())
        pins=info['files'] if prefix=='av_glyph' else info['hashes']
        if not all(trial.sha(ROOT/k)==v for k,v in pins.items()):raise ValueError('pin')
        if prefix=='av_glyph'and (trial.sha(elf)!=info['native']or trial.sha(root/'hia_q38.py')!=info['engine']):
            raise ValueError('native')
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    started=time.perf_counter()
    native=CarryNative(elf)
    wardrobe=final.Strap(native)
    legacy=trial.old.icon_set()
    banks=dict(legacy=trial.read.visual_bank(legacy),edited=trial.bank(trial.source.Wardrobe(native)))
    result=trial.arm('final',native,wardrobe,legacy,banks)
    return dict(result=result,total_q38=native.calls,total_time=time.perf_counter()-started,
        source=trial.sha(ROOT/'av_glyph_final.py'))
if __name__=='__main__':print(json.dumps(replay(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
