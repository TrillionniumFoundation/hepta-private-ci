"""Stage only exact consumer sources and subjects from existing checkouts, no compilation."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ndu_regenerate import INPUT,bind,check
from ndu_product import META
FROM_CI={
 "checked_mul_core.py": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/checked_mul_core.py",
 "checked_mul_x64.py": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/checked_mul_x64.py",
 "validate_ndu.py": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_machine_proof_resource_v2/validate_ndu.py",
 "core.json": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native/qualification/core.json",
 "ndu_box_monotonicity.so": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native/qualification/ndu_box_monotonicity.so",
 "ndu_box_monotonicity.o": "research/wsp_checkpoint_bridge_20261229_c072/ndu_box_monotonicity_native/qualification/ndu_box_monotonicity.o"
}

def stage(language,ci,work):
    work.mkdir(mode=0o700)
    src=work/'subject'
    queries=work/'queries'
    for name in INPUT:
        p=ci/FROM_CI[name] if name in FROM_CI else language/name
        check(not p.is_symlink() and p.is_file(),'file type '+name)
        out=src/name
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('xb') as f:f.write(p.read_bytes())
    bind(src,INPUT)
    for name,oid,identity,e in META:
        target=queries/name
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as f:f.write((ci/name).read_bytes())
    print(len(INPUT),'inputs staged')
if __name__=='__main__':
    stage(*(Path(n).resolve() for n in sys.argv[1:]))
