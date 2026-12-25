"""Lossless recovery of 116 natural source/input members and historical transport."""
from pathlib import Path
import gzip,hashlib,io,json,lzma
ROOT=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(n):
    assert isinstance(n,str) and n and not Path(n).is_absolute() and '..' not in Path(n).parts
    return n
def reconstruct():
    m=json.loads((ROOT/'SOURCE_STORAGE_MAP.json').read_bytes())
    assert m['schema']=='hepta.physics-semantic-source-storage.v2' and m['source_files_unchanged']
    assert len(m['members'])==116 and sum(x['bytes'] for x in m['members'])<8*1024**2
    files={};blocks=[]
    for f in m['members']:
        name=safe(f['path']);assert name not in files
        data=(ROOT/safe(f['storage_path'])).read_bytes()
        assert len(data)==f['storage_bytes'] and sha(data)==f['storage_sha256']
        if f['storage_encoding']=='gzip':
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:b=g.read(f['bytes']+1)
        else:
            assert f['storage_encoding']=='identity';b=data
        assert len(b)==f['bytes'] and sha(b)==f['sha256']
        prefix=bytes.fromhex(f['tar_prefix_hex']);padding=f['tar_padding_bytes']
        assert 0<=padding<512 and len(prefix)%512==0 and len(prefix)<=4096
        files[name]=b;blocks.extend([prefix,b,b'\0'*padding])
    assert 0<=m['trailing_zero_bytes']<=20480  # tar EOF blocks plus record padding
    blocks.append(b'\0'*m['trailing_zero_bytes']);tar=b''.join(blocks)
    assert len(tar)==m['original_tar']['bytes'] and sha(tar)==m['original_tar']['sha256']
    packed=lzma.compress(tar,format=lzma.FORMAT_XZ,check=lzma.CHECK_CRC64,preset=6)
    r={'scientific_members':116,'all_member_bytes_identical':True,'uncompressed_tar_identical':True,'historical_xz_bytes':len(packed),'historical_xz_sha256':sha(packed),'historical_xz_identical':len(packed)==m['original_xz']['bytes'] and sha(packed)==m['original_xz']['sha256'],'new_model_calls':0,'new_optimization':0}
    return files,tar,packed,r
def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
    files,tar,packed,r=reconstruct()
    if args.output:
        args.output.mkdir(parents=True,exist_ok=False)
        for name,raw in files.items():
            p=args.output/safe(name);p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(raw)
        if r['historical_xz_identical']:
            with (args.output/'source_inputs.tar.xz').open('xb') as f:f.write(packed)
    print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
