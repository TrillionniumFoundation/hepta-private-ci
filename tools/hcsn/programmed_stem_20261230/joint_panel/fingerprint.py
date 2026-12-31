"""Diagnostic only. Build the local artifact twice, do not load or approve it."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
EXPECTED='b904368062925df70beee2f3d72a45f7308986298a0a6b179fc8948987ed25b1'


def report(main,compiler):
    sys.path.insert(0,str(main.resolve()))
    manifest=main/'tools/hcsn/leased_stem_20261230/MANIFEST.json'
    if sha256(manifest.read_bytes()).hexdigest()!='c313ecd5f2f1751babe120d149d6fb47da4c410600da5dc908f0ec67153e073e':
        raise ValueError('unmatched upstream manifest')
    from tools.hcsn.leased_stem_20261230.hia_kernel import compile_kernel
    rows=[]
    for _ in range(2):
        with TemporaryDirectory(dir=HERE/'.scratch') as tmp:
            output=Path(tmp)
            r=compile_kernel(compiler.resolve(),output)
            elf=sha256((output/'affine_step.so').read_bytes()).hexdigest()
            if elf!=r['build']['artifact_sha256']:
                raise ValueError('build receipt mismatch')
            rows.append(dict(source=r['source_sha256'],kernel=r['kernel_python_sha256'],
                        reference=r['binary64_reference_sha256'],actual=elf))
    return dict(expected=EXPECTED,builds=rows,match=all(v['actual']==EXPECTED for v in rows))


if __name__=='__main__':
    print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
