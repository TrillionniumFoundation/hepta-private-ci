import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compact_sensor import *
base=Path('out_split01d/predictions.npz')
check(file_sha(base)==FULL,'prior')
with np.load(base,allow_pickle=False) as f:sig=cs.stamp(f)
r=run(Path('fg_full/t10k-images-idx3-ubyte'),Path('fsdd_public_pinned.zip'),['stem_patch_'+t+'.json' for t in cs.SIZES.values()],sig)
r['expected']=sig
print(json.dumps(r,indent=1,sort_keys=True))