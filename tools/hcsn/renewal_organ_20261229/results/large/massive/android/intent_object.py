"""Build a verified relocatable object and an unlabeled feature replay from local MASSIVE data."""
import hashlib,json,struct,subprocess
from pathlib import Path
from hcsn.leased_stem_20261230 import hia_kernel as kernel
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,reason):
    if not ok:raise ValueError(reason)
def run(d,hia,src,stage):
    program=src.read_bytes()
    need(sha(program)=='f77ed41bc1af219f9a6955fb6c57023e3960440223429f4f8f8501ce3539b2e3','program')
    asm,native,_=kernel._compiler(hia)
    doc=asm.assemble_program(program.decode('ascii'),source_name='intent.hepta')
    dest=d/'intent.o'
    out=native.build_program_machine(doc.as_dict(),dest,kind='object')
    need(out['ok']and out['machine_text_sha256']=='49a3674675338176ef2cd615f081135f5e2e5986a267a555feaee2d6e5c933dc','code')
    need(dest.read_bytes()[:6]==b'\x7fELF\x02\x01' and dest.read_bytes()[16:20]==b'\x01\x00>\x00','ELF64 x86_64 ET_REL')
    need(subprocess.check_output(['nm','-u',dest]).split()==[b'U',b'abort'],'unexpected imports')
    print(dest.name,sha(dest.read_bytes()),dest.stat().st_size,flush=True)
    seal=(stage/'mass_seal.json').read_bytes()
    need(sha(seal)=='878b165dddabad025f51e295952b6573a9d5acb3ba3b32d5f4a5bbd3445b5c7f','lock')
    raw=(stage/'mass_active.json').read_bytes()
    need(sha(raw)==json.loads(seal)['active'],'order')
    features=json.loads(raw)
    need(len(features)==5948,'n')
    packet=d/'lanes.bin'
    with packet.open('xb') as f:
        for active in features:
            need(active==sorted(set(active))and 0<=active[0]<=active[-1]<199,'flag')
            lanes=[0]*4
            for i in active:lanes[i//50]|=1<<(i%50)
            f.write(struct.pack('<4Q',*lanes))
    print(packet.name,sha(packet.read_bytes()),packet.stat().st_size,flush=True)
