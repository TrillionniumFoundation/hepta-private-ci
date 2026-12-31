"""Load the pinned release without mutating source or saved model."""
from pathlib import Path
from hashlib import sha256
import sys,numpy as np,json
HERE=Path(__file__).resolve().parent
ROOT='tools/hcsn/leased_stem_20261230'
CHECK='6f5380a13dca02e9b2cd66e285b388473efce800bef2836f52c9cf9546532c20'
MODEL='e83a67a5ec847e38e0595704aff7414819d22361c7f9149effc23916045c0173'
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return sha256(b).hexdigest()
def load(src,deps,build):
    src=Path(src).resolve()
    raw=(src/'SHA256SUMS').read_bytes()
    need(sha(raw)==CHECK,'manifest')
    items=dict((v,k)for k,v in (s.split('  ')for s in raw.decode().splitlines()))
    need(len(items)==34 and all(sha((src/k).read_bytes())==v for k,v in items.items()),'source')
    sys.path.insert(0,str(src))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep,compile_kernel
    a=src/ROOT
    m=Stem.loads((a/'hepta_hcsn_leased_stem_v1.npz').read_bytes())
    need(m.identity==MODEL and m.backend=='hia-f64'and m.exact_receipt,'profile')
    b=compile_kernel(deps,build)
    need(b['source_sha256']==items[ROOT+'/affine_step.hepta'],'kernel ABI')
    expected=json.loads((a/'HIA_KERNEL_QUALIFICATION.json').read_text())
    identity=dict(sources=CHECK,npz=items[ROOT+'/hepta_hcsn_leased_stem_v1.npz'],model=MODEL,core=m.core_id,
        runtime=m.runtime,compiler=b['compiler_implementation_sha256'],reference=b['binary64_reference_sha256'],
        source=b['source_sha256'],artifact=b['build']['artifact_sha256'],numpy=np.__version__,
        object=b['build']['object_sha256'])
    identity['published_elf_match']=identity['artifact']==expected['build']['build']['artifact_sha256']
    identity['published_object_match']=identity['object']==expected['build']['build']['object_sha256']
    return m,NativeAffineStep(build),identity
def clone(m,**kw):
    from tools.hcsn.leased_stem_20261230.model import Stem
    d=dict(config=m.config,core=m.core,readout=m.readout,rates=m.rates,memory_weights=m.memory_weights,
           encoder=m.encoder,backend=m.backend,parent=m.identity,contract=m.contract,exact_receipt=m.exact_receipt)
    return Stem(**{**d,**kw})
