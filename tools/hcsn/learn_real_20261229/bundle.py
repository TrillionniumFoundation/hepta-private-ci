"""Build an offline Rust job from the independently frozen 03 tree and a replay input."""
import argparse
import base64
import bz2
import json
import lzma
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_real_20261229'
sys.path.insert(0,str(HERE.parent/'learn_v2_20261229'))
import assemble as parent

PIN03='ecfdefad2251f1ff256f954892d9582e7aa244c2a0df7a2979535f9b5f46f10e'
INDEX03='44a22f59a391b19979ca0616adfacf2082f176237c5932ef4c95410c299ac96d'
INPUT='578e7ef4b19048fc8dc23d3a09ddd7fc534bd622dd0f32f86a2cca41014949ff'


def report_from_packet(data):
    from job import ensure,sha
    ensure(data[:8]==b'Q61HCSN1' and struct.unpack_from('<H',data,40)==(349,),'format')
    n=42+28*1025*4+349*4096
    audit=bytearray()
    totals=[0]*6
    for _ in range(92):
        labels=[data[n+j*123+8] for j in range(16)]
        ensure(set(labels)<={0,1},'labels')
        offset=n+16*123
        for arm in range(6):
            values=list(struct.unpack_from('<ii',data,offset+arm*8))
            for step in range(8):
                q=struct.unpack_from('<i',data,offset+48+(6*step+arm)*4)[0]
                values.append(q)
                if step<7:
                    totals[arm]+=(max(0,min(q,1<<24))-labels[9+step]*(1<<24))**2
            audit.extend(struct.pack('<10q',*values))
        n+=13476
    ensure(n==len(data) and len(audit)==44160,'packet count')
    return dict(scores_sha256=sha(audit),feature_sha256=INPUT,squared=totals)


def source(repo,old,later,history,packet):
    tree,initial,raw=parent.assemble(repo,old,later,history)
    from job import apply_delta,ensure,sha,blob_id,index_id
    ensure(sha(raw)==PIN03 and tree['index_sha256']==INDEX03,'03 base')
    src=raw.decode()
    def get_data(key):
        match=re.search(r"(?m)^"+key+r"=bz2\.decompress\(base64\.b64decode\(b'([A-Za-z0-9+/=]+)'",src)
        return json.loads(bz2.decompress(base64.b64decode(match[1],validate=True)))
    base,files=get_data('BASE'),get_data('FILES')
    def replay(delta):
        with TemporaryDirectory() as td:
            root=Path(td)
            for k,v in files.items():
                (root/k).parent.mkdir(parents=True,exist_ok=True)
                (root/k).write_text(v)
            apply_delta(root,delta)
            return {f.relative_to(root).as_posix():f.read_text() for f in root.rglob('*.rs')
                    if f.read_text()!=files.get(f.relative_to(root).as_posix())}
    changes=replay(initial)
    check={**base,**{k:blob_id(v.encode()) for k,v in changes.items()}}
    ensure(index_id(check)==INDEX03,'03 replay')
    name=parent.ROOT+'cell_temporal_v2_journal_tests.rs'
    changes[name]+='\n#[path = "q61_real_replay.rs"]\nmod real;\n'
    changes[parent.ROOT+'q61_real_replay.rs']=(HERE/'real.rs').read_text()
    delta=''.join(parent.delta_for(k,files.get(k,''),v) for k,v in sorted(changes.items())).encode()
    ensure(replay(delta)==changes and len(changes)==10,'actual patch')
    names={k:dict(before=base.get(k),tree=blob_id(v.encode()),sha256=sha(v.encode()))
           for k,v in sorted(changes.items())}
    final={**base,**{k:v['tree'] for k,v in names.items()}}
    ensure(len(final)==188,'tree size')
    tree.update(files=names,tree_files=len(final),index_sha256=index_id(final),
                patch_sha256=sha(delta),parent_tree=INDEX03)
    data=packet.read_bytes()
    packed=lzma.compress(data,format=lzma.FORMAT_XZ,preset=6)
    actual=json.loads((OUT/'RESULT.json').read_bytes())['physical']
    ensure(len(data)==actual['packet_bytes'] and sha(data)==actual['packet_sha256'],'wire identity')
    facts=report_from_packet(data)
    facts.update(length=len(packed),xz_sha256=sha(packed),bytes=len(data),sha256=sha(data))
    # The inherited runner's source and entire assembly are frozen by PIN03.
    start=src[:src.index("PREFIX='cell_journal::")]
    engine=src[src.index('def dispatch('):src.index('BASE=bz2.decompress')]
    def replace(a,b):
        nonlocal engine
        ensure(engine.count(a)==1,a)
        engine=engine.replace(a,b)
    replace("        def run(args,build=False,timeout=120):",
            "        install_input(common,work)\n        def run(args,build=False,timeout=540):")
    replace('==351 and focus','==352 and focus')
    replace('350 filtered out','351 filtered out')
    replace('ok. 351 passed','ok. 352 passed')
    replace("r'Q61-(?:TRACE|COLD|ARM|RESTORED) [A-Za-z0-9 _-]+'",
            "r'REAL-(?:COUNTS|SQUARED) [0-9 ]+'")
    replace("        entire=False","        evidence=collect(work,runlines)\n        entire=False")
    replace("        result=dict(tree=", "        result=dict(replay=evidence,tree=")
    merged=start+(HERE/'transport.py').read_text()+'\n'+engine
    for key,payload in [('BASE',parent.canonical(base)),('TREE',parent.canonical(tree)),
                        ('DELTA',delta),('FILES',parent.canonical(files))]:
        merged+='\n'+key+'=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(payload)))+',validate=True))\n'
        merged+='ensure(sha('+key+')=='+repr(sha(payload))+','+repr(key+' transport')+')\n'
    merged+='\nWIRE='+repr(facts)+'\n'
    merged+=src[src.index('args=sys.argv[1:]'):].replace('args=sys.argv[1:]','args=sys.argv[2:]')
    ensure(len(merged.encode())<300_000,'compact stdin job')
    compile(merged,'q61-real-job','exec')
    return tree,merged.encode(),packed,facts


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','v2','history','packet','folder'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    tree,script,packed,facts=source(a.repo,a.old,a.v2,a.history,a.packet)
    from job import sha
    a.folder.mkdir(parents=True,exist_ok=True)
    for name,data in [('run.py',script),('data.xz',packed)]:
        with (a.folder/name).open('xb') as out:
            out.write(data)
    print(json.dumps(dict(tree=tree,wire=facts,script_sha256=sha(script),script_bytes=len(script)),
                     sort_keys=True,indent=2))
