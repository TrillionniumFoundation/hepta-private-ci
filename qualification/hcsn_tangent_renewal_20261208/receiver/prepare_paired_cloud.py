"""Prepare the frozen actual-data package. This script does not fit a model."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import shutil
import tarfile


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--models',type=Path,required=True)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--law',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    here=Path(__file__).resolve().parent;dest=args.out
    dest.mkdir(parents=True,exist_ok=False)
    files={}
    source=args.source
    for name in ('receiver.py','fit.py'):files['source/'+name]=source/name
    for seed in (271,577,911):files[f'parents/parent_{seed}.npz']=args.models/f'parent_{seed}.npz'
    for split in ('old_cal','old_dev','new_cal','new_dev','old_test','new_test'):
        files[f'data/{split}.npz']=args.data/f'{split}.npz'
    files['data/RESTORE.json']=args.data/'RESTORE.json'
    files['law.npz']=args.law
    for name in ('receiver_jvp.py','fit_receiver_jvp.py','run_receiver_comparison.py','MATCHED_RECEIVER_PROTOCOL.md','run_paired_cloud.py'):
        files[name]=here/name
    for rel,src in files.items():
        dst=dest/rel;dst.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(src,dst)
    rawlaw=(dest/'law.npz').read_bytes()
    n=len(rawlaw)-len(rawlaw)%16
    shuffled=b''.join(rawlaw[i:n:16] for i in range(16))+rawlaw[n:]
    packedlaw=lzma.compress(shuffled,format=lzma.FORMAT_XZ,
        filters=[{'id':lzma.FILTER_DELTA,'dist':1},{'id':lzma.FILTER_LZMA2,'preset':9|lzma.PRESET_EXTREME}])
    decoded=lzma.decompress(packedlaw);restored=bytearray(len(rawlaw));size=n//16
    for i in range(16):restored[i:n:16]=decoded[i*size:(i+1)*size]
    restored[n:]=decoded[n:]
    assert restored==rawlaw
    (dest/'law.npz.xz').write_bytes(packedlaw)
    manifest={'study':'Exact-JVP hidden receiver vs same-site direct finite difference/BP/rank3 LoRA',
              'budgets_cpu_seconds':[3,15],'seeds':[271,577,911],'total_optimization_cpu_seconds':216,
              'data_status':'1560 original WAV and PCM hashes verified; four cal/dev NPZs byte-identical to historical sources; historical test replay.',
              'law_transport':'Original law.npz bytes losslessly encoded as 16 byte planes, delta1, XZ; exact inverse and original SHA256 verified before use.',
              'files':{rel:hashlib.sha256((dest/rel).read_bytes()).hexdigest() for rel in sorted(files)}}
    (dest/'PACKAGE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=dest.with_suffix('.tar.xz')
    with tarfile.open(archive,'w:xz',preset=9) as tar:
        for path in sorted(dest.rglob('*')):
            if path.is_file() and path.name!='law.npz':tar.add(path,arcname=str(path.relative_to(dest)))
    print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,
                      'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'files':len(files)+1}))


if __name__=='__main__':main()
