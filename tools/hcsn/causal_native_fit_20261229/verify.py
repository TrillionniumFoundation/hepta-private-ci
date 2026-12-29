"""Static replay of pinned trees, aggregate counts, bindings and PFT manifests. Runs no project code."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import zipfile

HERE = Path(__file__).resolve().parent
TREE = '988eb1a313a13eaaa1aa07795ce6cccf3aa414ae'
OVERLAY = {
    'hepta-neuron/examples/native_fit.rs',
    'hepta-neuron/examples/native_binding.rs',
    'hepta-learning-artifacts/examples/native_shards.rs',
}
SIZES = [('0.1B',24,1024,99064957,27677), ('0.5B',30,2048,498685179,56379),
         ('1B',38,2560,985933949,70713)]
ROLES = ['PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN']


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(name):
    return json.loads((HERE / name).read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def oid(kind, data):
    return hashlib.sha1(kind + b' %d\0' % len(data) + data).digest()


def tree(root, path):
    entries = []
    for file in path.iterdir():
        name = os.fsencode(file.name)
        if file.relative_to(root).as_posix() in OVERLAY:
            check(not file.is_symlink() and file.read_bytes() == (HERE/file.name).read_bytes(), 'example')
            continue
        if file.is_symlink():
            mode, digest = b'120000', oid(b'blob',os.fsencode(os.readlink(file)))
        elif file.is_dir():
            mode = b'40000'
            digest = tree(root, file)
            if digest is None:
                continue
        else:
            check(file.is_file(), 'regular source')
            mode = b'100755' if file.stat().st_mode & 0o111 else b'100644'
            digest = oid(b'blob',file.read_bytes())
        key = name + (b'/' if mode == b'40000' else b'')
        entries.append((key, mode + b' ' + name + b'\0' + digest))
    if not entries:
        return None
    return oid(b'tree',b''.join(x for _,x in sorted(entries)))


def check_tree(root, sources):
    check(tree(root,root).hex() == TREE, 'codex-rs tree')
    for p,h in sources['main_blobs'].items():
        check(oid(b'blob',(root/p.removeprefix('codex-rs/')).read_bytes()).hex() == h, p)


def check_npz(base, g):
    d = base/'results'/g['preset']
    check(sha((base/'stem.py').read_bytes()) == g['stem_py_sha256'], 'generator')
    check(sha((d/'manifest.json').read_bytes()) == g['manifest_sha256'], 'registered tensor order')
    check(sha((d/'weights.npz').read_bytes()) == g['npz_sha256'], 'registered NPZ')
    with zipfile.ZipFile(d/'weights.npz') as z:
        def raw(key):
            data = z.read(key+'.npy')
            check(data[:8] == b'\x93NUMPY\x01\x00','npy format')
            return data[10+int.from_bytes(data[8:10], 'little'):]
        check(raw('version') == struct.pack('<q',1), 'version')
        check(raw('gain').hex() == g['gain_f32le'] and raw('preset').decode('utf-32-le') == g['preset'], 'gain')
        book, head = raw('book'), raw('head')
        check(sha(book) == g['book_sha256'] and sha(head) == g['head_sha256'], 'compact tensors')
        return head


def check_manifest(r, kind, payloads=None):
    item, g, graph = r[kind], r['graph'], r['graph_digest']
    keys = ['book','head'] if kind=='compact' else ROLES
    sizes = [g['book_bytes'],g['head_bytes']] if kind=='compact' else [g['head_bytes']//7]*7
    check(item['owners']==len(keys) and item['bytes']==sum(sizes), 'owner sizes')
    manifest = bytes.fromhex(item['manifest_hex'])
    check(sha(manifest) == item['manifest_digest'], 'PFT manifest')
    header = (b'hepta.pft.parameter-shards.v1\0' + bytes.fromhex(g['full_stream_sha256']+graph+item['variable_layout_digest'])
              + struct.pack('>QQQ',1,len(keys),sum(sizes)//4))
    check(manifest.startswith(header) and len(manifest)==len(header)+96*len(keys),'PFT header')
    layout = f'HCSN.fit.v1/{kind}/le-f32/{graph}'
    for i,(key,n) in enumerate(zip(keys,sizes)):
        off = len(header)+i*96
        block = manifest[off:off+96]
        check(struct.unpack('>QQQQ',block[:32]) == (i,n//4,n,1), 'PFT dimensions')
        spec = sha(f'HCSN.fit.v1/{kind}/le-f32/{graph}/{key}/{n//4}'.encode())
        check(block[32:64].hex() == spec, 'PFT owner layout')
        layout += f'/{i}/{spec}/{n//4}'
        if kind=='compact':
            check(block[64:].hex()==g[key+'_sha256'], 'compact payload')
        elif payloads is not None:
            check(block[64:].hex()==sha(payloads[i*n:(i+1)*n]),'role payload')
    check(sha(layout.encode()) == item['variable_layout_digest'], 'PFT layout')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--codex-rs', type=Path)
    ap.add_argument('--stem', type=Path)
    args = ap.parse_args()
    refs = read('SOURCES.json')
    check(refs['main']=='a8119162d689c9b5ee950ff85bad29226a501c78' and refs['codex_rs_tree']==TREE
          and refs['research']=='0fc6253beb6e423c612f0945d309d28045e6aeb6', 'commits')
    if args.codex_rs:
        check_tree(args.codex_rs,refs)
    fit, bundle, shard = (read(name+'.json') for name in ('RESULTS','BINDINGS','SHARDS'))
    builds = read('BUILDS.json')
    for kind,record in [('fit',fit),('binding',bundle),('shards',shard)]:
        b=builds[kind]
        check(sha((HERE/('native_'+kind+'.rs')).read_bytes()) == b['source_sha256'],'source')
        check(record['binary_sha256']==b['binary_sha256'] and b['status']==0 and len(record['rows'])==3,'binary')
    check(fit['exit']==0 and bundle['exit']==0 and len(bundle['references'])==3,'clean test exits')
    for i,(tag,l,d,changed,modified) in enumerate(SIZES):
        f,b,r,q = fit['rows'][i],bundle['rows'][i],shard['rows'][i],bundle['references'][i]
        g = r['graph']
        n = 32*d + 4*l*d*(d+1) + 28*(d+1)
        check(tag == f['size'] == b['size'] == q['size'] == g['preset'],'size')
        check(g['width']==d and g['layers']==l and g['roles']==ROLES and g['gain_f32le']=='0000803e','layout')
        check(g['book_bytes']==4*(4*d+1) and g['head_bytes']==112*(d+1),'compact shape')
        check(f['state_bytes']==16*l*d and f['state_words']==2*l*d,'state')
        counts = list(f['coefficients'].values())
        check(sum(x['values'] for x in counts)==n and sum(x['changed'] for x in counts)==changed,'Q24 count')
        check(all(x['range_rejected']==0 and x['largest_residual']==2**-25 for x in counts),'Q24 range')
        check(sum(x['changed_coefficients'] for x in f['heads'])==modified==f['coefficients']['readout']['changed'],'heads')
        check([x['name'] for x in f['heads']]==ROLES and sum(x['sign_key_range_rejected'] for x in f['heads'])==5,'stress')
        check(b['split_records']==2 and b['authority']=='DENY_ALL' and b['idempotent_replay']
              and b['whole_successor']=='new_whole_base_rejected','owner')
        check(b['routes'][0]['stem_rule_all_legal']=='abstain' and b['routes'][0]['native_margin_zero_u']=='branch.0'
              and all(z['native_margin_forced_u']=='abstain' for z in b['routes']),'route')
        check(g['head_sha256']==q['head'] and g['full_stream_sha256']==q['whole']==fit['weights'][tag][1], 'weight binding')
        check(g['full_bytes']==n*4==r['expanded_equal_bytes']==q['head_bytes']+q['prefix_bytes'], 'bytes')
        check(r['expanded_tensor_count']==8*l+2, 'tensor count')
        check(sha(json.dumps(g,sort_keys=True,separators=(',',':')).encode())==r['graph_digest'],'graph')
        k=(4*n+(1<<26)-1)//(1<<26)
        check(k==len(r['chunks'])==int(r['full_check'][0]) and r['full_check'][1]==
              ('verified' if k<=16 else 'binding_mismatch'), 'full shard capacity')
        check_manifest(r,'compact')
        check_manifest(r,'roles',check_npz(args.stem,g) if args.stem else None)
    print('three sizes, metadata CAS and two shard layouts verified')


if __name__ == '__main__':
    main()
