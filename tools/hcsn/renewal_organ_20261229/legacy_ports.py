"""Offline source inventory and structural PFT cross-check. Never imports repository code."""
import argparse
from collections import Counter
from hashlib import sha1, sha256
import json
import math
from pathlib import Path
import re
import struct

MAIN = 'b5b4cf1fe2305c1c620dc2a8c77754936e439fae'
CRATES = ('hepta-neuron', 'hepta-agentd', 'hepta-learning-artifacts')
EXTRA = {
    'lib.rs', 'continuous_time.rs', 'shared_terminal_runtime.rs',
    'shared_terminal_runtime_protocol.rs', 'shared_terminal_pen_runtime.rs',
    'owner_pft_contract.rs', 'owner_pft_sidecars.rs', 'pft_boundary_candidate.rs',
    'pft_parameter_shards.rs', 'pft_parameter_shard_storage.rs',
    'pft_parameter_shards_publication_tests.rs',
}
WORDS = ('ProgrammaticWeightEdit', 'validate_hcsn_research_outcome_v2', 'ProtectedMinimaxEdit',
         'prepare_hcsn_publication_v2', 'load_hcsn_parameters_v2', 'HcsnRenewalConfigV1',
         'HcsnStreamingUpdatePortV1', 'HcsnQviProfileV1', 'PftParameter', 'Q38', 'DENY_ALL',
         'LoadPenPhase', 'ShardedPayloadRequired', 'prepare_pft_sharded_boundary_publication_v1',
         'publish_with_shards', 'hcsn.training.start', 'hcsn.training.cancel')
def require(cond, why):
    if not cond:
        raise ValueError(why)

def sha(data):
    return sha256(data).hexdigest()

def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode('ascii')

def selected(p):
    a = p.split('/')
    return len(a) >= 3 and a[0] == 'codex-rs' and a[1] in CRATES and p.endswith('.rs')

def index(tree, history):
    t = json.loads(tree.read_bytes())
    h = json.loads(history.read_bytes())
    require(len(t) == 29028 and len(h) == 695, 'scope')
    main = {p: (b, s) for p, b, s in t if selected(p)}
    old = sorted([p, b, tip, n, main.get(p, (None,))[0]] for b, entries in h.items()
                 for p, tip, n in entries if selected(p))
    keep = sorted([p,b,s] for p,(b,s) in main.items() if 'hcsn' in p.lower() or p.split('/')[-1] in EXTRA)
    return dict(main_pin=MAIN, all_main_rs=len(main), historical=old, main=keep)

def inspect(ix, cache):
    rows = {}
    def read(b, size=None):
        require(re.fullmatch('[0-9a-f]{40}', b), 'oid')
        path = cache / b
        require(not path.is_symlink() and path.is_file() and path.stat().st_size < 4_000_000, b)
        raw = path.read_bytes()
        require(sha1(b'blob %d\0' % len(raw) + raw).hexdigest() == b, b)
        require(size is None or size == len(raw), 'size')
        lines = raw.decode('utf8').splitlines()
        hits = {w:[i for i,s in enumerate(lines,1) if w in s] for w in WORDS}
        rows[b] = dict(lines=len(lines), bytes=len(raw), tokens={w:v for w,v in hits.items() if v})
    for p,b,s in ix['main']:
        read(b,s)
    hist = ix['historical']
    for p,b,tip,n,base in hist:
        require(re.fullmatch('[0-9a-f]{40}', tip) and n >= 1 and b != base, 'tip or identity')
        read(b)
    paths = {row[0] for row in hist}
    same_path = {row[0] for row in hist if row[-1]}
    return dict(historical_unique_blobs=len({row[1] for row in hist}), historical_paths=len(paths),
                representative_tips=len({row[2] for row in hist}), same_main_path_different_content=len(same_path),
                paths_absent_from_main=len(paths - same_path), main_selected=len(ix['main']),
                historical_by_crate=dict(Counter(p.split('/')[1] for p,*_ in hist)),
                token_counts_by_historical_blob={w:sum(w in rows[b]['tokens'] for b in {o[1] for o in hist})
                                                for w in WORDS}, objects=rows)

def shards(d, bundles):
    """Recompute the format, source and payload identities. No Rust/host execution."""
    magic = b'hepta.pft.parameter-shards.v1\0'
    files = ('ink.py','ink_alt.py','perception.py','field_edit.py','forward.py','batched.py')
    sources = {f:sha((d/f).read_bytes()) for f in files}
    result = []
    records = json.loads((d/'pft_child.json').read_bytes())
    require([i['size'] for i in records] == ['0.1B','0.5B','1B'], 'size set')
    for item, width in zip(records, (1024,2048,2560), strict=True):
        size = item['size']
        parent = sha((d/'weights'/(size+'.json')).read_bytes())
        graph = sha(canon(dict(sources=sources,variant='frozen-renewal-PERC1',size=size)))
        layouts = [dict(name=n,shape=s,order='C',dtype='<f4') for n,s in
                   [('decoder',[32,width]), ('field',[8640,320])]]
        wire = bytes.fromhex(item['manifest_hex'])
        require(len(wire)==342 and wire.startswith(magic) and sha(wire)==item['manifest_sha256'], 'frame')
        require(item['parent']==parent and item['formats']==layouts, 'PERC contract')
        offset=len(magic)
        require(wire[offset:offset+96].hex()==parent+graph+sha(canon(layouts)), 'parent+graph+layout')
        n = 32*width + 8640*320
        require(struct.unpack_from('>3Q',wire,offset+96)==(1,2,n), 'generation, owners, parameters')
        if bundles:
            require((bundles/size/'shards.v1').read_bytes()==wire, 'on-disk manifest')
        digests=[]
        for i,l in enumerate(layouts):
            start = offset + 120 + 96*i
            count = math.prod(l['shape'])
            require(struct.unpack_from('>4Q',wire,start)==(i,count,count*4,1), 'ordered owner, size, tag')
            require(count*4 <= 64*1024*1024 and wire[start+32:start+64].hex()==sha(canon(l)), 'layout')
            dig = wire[start+64:start+96].hex()
            if bundles:
                path = bundles/size/('owner-%d.f32le'%i)
                require(path.stat().st_size==count*4 and sha(path.read_bytes())==dig, 'actual shard')
            digests.append(dig)
        result.append(dict(size=size,parameters=n,bytes_per_owner=[32*width*4,8640*320*4],
                           manifest_bytes=len(wire),manifest_sha256=sha(wire),payload_sha256=digests))
    require(len({r['payload_sha256'][1] for r in result})==1, 'field identity')
    return dict(source_sha256=sources, identity_checks=result, actual_shards_read=6 if bundles else 0,
                rust_executed=False,owner_admission_proven=False)

def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--tree',type=Path)
    ap.add_argument('--history',type=Path)
    ap.add_argument('--from-report',type=Path)
    ap.add_argument('--cache',type=Path,required=True)
    ap.add_argument('--model-dir',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--shards',type=Path)
    a=ap.parse_args()
    if a.from_report:
        ix=json.loads(a.from_report.read_bytes())['index']
    else:
        require(a.tree and a.history, 'supply --tree and --history, or --from-report')
        ix=index(a.tree,a.history)
    require(ix['main_pin']==MAIN and len(ix['historical'])==97 and len(ix['main'])==26,'fixed selection')
    result=dict(index=ix, static=inspect(ix,a.cache), pft=shards(a.model_dir,a.shards))
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':')))

if __name__=='__main__':
    run()
