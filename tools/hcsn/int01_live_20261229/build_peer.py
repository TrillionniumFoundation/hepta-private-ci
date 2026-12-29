"""Construct an auditable, self-contained CPU worker from pinned, existing public model code."""
from pathlib import Path
from hashlib import sha256
import argparse
import base64
import json
import zlib
import struct
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'int01_host_20261229'))
from normalize import checked,sha,need,BRIDGE,canonical,SIZES

FACTORS={'0.1B':'27eeaf476d360bcbb6432dd28b58e19a3875b183c5a457e2068f58f8e3d7a8b1',
         '0.5B':'ecc9561cd25646f9a29bf05bbc6fbdeb18a81ebb1a1925cf8e64ce84911c7cd2',
         '1B':'e3b1ac9750f6a17a3ad26950c3484fdba72e9db4708da520c7d9e9e7d3e07465'}


def part(src,a,b):
    j=src.index(a)
    return src[j:src.index(b,j)]


def build(repo,assets,size):
    cpu=repo/'tools/hcsn'
    model=checked(cpu/'standalone_20261228/hcsn.py',
                  '796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c').decode()
    emit=checked(cpu/'device_readout_20261228/emit.py',
                 'b27297a899c0c99eb55a8947e87911dbd1301ae30819aab117f033ea851e49a3').decode()
    readout=checked(cpu/'forward_panel_20261229/commit.py',
                    '984eea923837811e020a84245741f67e08aa387f375ec67d4433eda1f5aa1d3d').decode()
    record=json.loads(checked(repo/'research/hcsn_int01_20261229/BRIDGE.json',BRIDGE))
    pins=next(item for item in record['results'] if item['size']==size)
    child=pins['candidates'][3]
    patch=checked(assets/'pred'/f'{size}.s3.f32',child['patch_sha256'])
    original=checked(assets/'drive'/size/'factors.npy',FACTORS[size])
    need(original.startswith(b'\x93NUMPY\x01\x00'),'factor format')
    start=10+struct.unpack('<H',original[8:10])[0]
    factor=original[start:]
    need(len(factor)==4*(len(patch)-4),'factor dimensions')
    material=dict(size=size,ids=[[pins['base_sha256'],pins['seven_heads_sha256']],
                                 [child['weights_sha256'],child['seven_heads_sha256']]])
    for name,data in [('factor',factor),('patch',patch)]:
        material[name]=base64.b64encode(zlib.compress(data,9)).decode()
        material[name+'_sha256']=sha(data)
    src=emit[:emit.index('def aggregate(')]
    src+=part(model,'def require(','def pinned(')
    src+=part(model,'def renewal(','def levels(')
    src+=part(model,'def normalize(','def proposals(')
    src+=part(readout,'def quant(','def clip(')
    src+='class PhysicalModel:\n'+part(model,'    def affine(','    def receipt(')
    src+='\nMATERIAL='+repr(material)+'\n\n'+(HERE/'peer.py').read_text()
    compile(src,'physical-cpu-peer','exec')
    return src.encode(),material['ids']


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    raw,_=build(a.repo,a.assets,a.size)
    a.output.write_bytes(raw)
    print(len(raw),sha(raw))
