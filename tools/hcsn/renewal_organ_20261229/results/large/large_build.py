"""Re-emit complete direct-stem F32 payloads on CPU using the unmodified source."""
import hashlib,shutil
from pathlib import Path
from clock_draw import save,sha
from hcsn.direct_stem_20261227 import program
from hcsn.foundation_20261227.artifacts import verify_checkpoint
EXPECTED={"0.1B":["ecfb28a1ac1a30965316f653fe0bba2023c9908c54f488440c500f48df9d6077",100824092],"0.5B":["69f5a7c829e235717fc2eb3ff14ea015aa101aa0a2ded8729649f05640d4d5c7",503687196],"1B":["34668b60b2f27dc786279344821d72da9e13f3378799505a89c18c597793a49e",996692508]}
def build(out):
    if program.compiler_source_hash()!='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081':
        raise ValueError('compiler')
    result={}
    for name,(prior,num)in EXPECTED.items():
        folder=out/name
        if not folder.exists():
            if shutil.disk_usage(out).free<4*num+(2<<30):raise OSError('disk margin')
            program.build(name,folder,8)
        manifest=verify_checkpoint(folder)
        digest=sha((folder/'manifest.json').read_bytes())
        if manifest['counts']['parameter_scalars']!=num:raise ValueError('shape')
        result[name]=dict(manifest=digest,prior=prior,matched=(prior==digest),
                    counts=manifest['counts'],tensors=len(manifest['tensors']))
        print(name,digest,result[name]['matched'],num,flush=True)
    save(out,'large_base.json',result)
