"""Offline independent Python-integer and explicit binary32 checks. Does not execute Rust."""
import argparse
import hashlib
import json
import operator
import ast
import os
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = 1 << 24
M = (Q + 24) // 25
TREE = '988eb1a313a13eaaa1aa07795ce6cccf3aa414ae'


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(kind, data):
    return hashlib.sha1(kind + b' %d\0' % len(data) + data).digest()


def root_digest(root, path):
    items = []
    for f in path.iterdir():
        name = os.fsencode(f.name)
        if f.relative_to(root).as_posix() in {'hepta-neuron/examples/route_guard.rs',
                                               'hepta-neuron/examples/INPUTS.json'}:
            check(not f.is_symlink() and f.read_bytes() == (HERE/f.name).read_bytes(), 'overlay')
            continue
        if f.is_symlink():
            mode, digest = b'120000', oid(b'blob', os.fsencode(os.readlink(f)))
        elif f.is_dir():
            mode, digest = b'40000', root_digest(root, f)
            if not digest:
                continue
        else:
            check(f.is_file(), 'regular input')
            mode = b'100755' if f.stat().st_mode & 0o111 else b'100644'
            digest = oid(b'blob', f.read_bytes())
        key = name + (b'/' if mode==b'40000' else b'')
        items.append((key, mode+b' '+name+b'\0'+digest))
    return oid(b'tree', b''.join(data for _,data in sorted(items))) if items else None


def trunc(value):
    return value//Q if value >= 0 else -((-value)//Q)


def f32(x):
    return struct.unpack('<f',struct.pack('<f',x))[0]


def dot(x,row):
    z = 0.0
    for xi,wi in zip(x,row):
        z = f32(z + f32(xi*wi))
    return f32(z+row[-1])


def pick(score,mask,fp=False):
    legal = sorted((i for i in range(4) if mask & 1<<i),key=score.__getitem__,reverse=True)
    if not legal:
        return 4
    gap = score[legal[0]] - (max(0,score[legal[1]]) if len(legal)>1 else 0)
    good = f32(gap)>=f32(.04) if fp else gap>=M
    return legal[0] if good else 4


def reconstruct(data,d,frame):
    raw = struct.unpack('<%df'%(8*d+4),data)
    x = raw[frame*d:(frame+1)*d]
    q = [round(a*Q) for a in x]
    scores, sums = [], []
    for i in range(4):
        off = 4*d+i*(d+1)
        row = raw[off:off+d+1]
        scores.append(dot(x,row))
        sums.append(round(row[-1]*Q)*Q + sum(map(operator.mul,q,[round(w*Q) for w in row[:-1]])))
    return scores,sums


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', type=Path)
    ap.add_argument('--codex-rs',type=Path)
    ap.add_argument('--vectors',type=Path)
    args = ap.parse_args()
    pins,rows,out,build,src = [json.loads((HERE/f).read_bytes()) for f in
        ('INPUTS.json','ROUTES.json','EVIDENCE.json','build.json','SOURCES.json')]
    check(build['status']==0 and sha((HERE/'route_guard.rs').read_bytes())==build['source_sha256'],'build')
    check(src['codex_rs_tree']==TREE,'commit')
    if args.codex_rs:
        check(root_digest(args.codex_rs,args.codex_rs).hex()==TREE,'Git tree')
    if args.vectors:
        data = args.vectors.read_bytes()
        check(oid(b'blob',data).hex()==src['research_blobs']['tools/hcsn/causal_execute_20261229/vectors.json'],'events')
        rust = (HERE/'keys.rs').read_text()
        events = ast.literal_eval(rust.split('const EVENTS:')[1].split('=',1)[1].split(';',1)[0])
        for model in json.loads(data)['models']:
            check(model['events']==events and model['rest']==[4596297,11996549], 'event table')
    check((len(rows),len(out['fp32']),out['identity_refused'])==(192,12,15), 'counts')
    diff = 0
    for i,tag in enumerate(['0.1B','0.5B','1B']):
        pin = pins[tag]
        d = pin['width']
        if args.inputs:
            data = (args.inputs/(tag+'.f32')).read_bytes()
            check(len(data)==pin['bytes']==16*(2*d+1) and sha(data)==pin['sha256'], 'input')
            check(sha(data[:16*d])==pin['key_sha256'] and sha(data[16*d:])==pin['act_sha256'], 'keys and head')
        for frame in range(4):
            f = out['fp32'][i*4+frame]
            check((f['size'],f['frame'])==(tag,frame),'F32 coordinates')
            scores = list(map(f32,f['scores']))
            if args.inputs:
                expected, sums = reconstruct(data,d,frame)
                check(scores==expected,'F32 logits')
            for mask in range(16):
                r = rows[(i*4+frame)*16+mask]
                check((r['size'],r['frame'],r['mask'])==(tag,frame,mask),'coordinates')
                a,y = r['raw_q24'],r['routed_q24']
                check(len(a)==len(y)==4 and max(map(abs,a))<=4*Q,'domain')
                if args.inputs:
                    check(a==list(map(trunc,sums)), 'original affine')
                    check(y==[trunc(s if mask&1<<j else s-4*Q*Q) for j,s in enumerate(sums)],'masked affine')
                for j in range(4):
                    ok = y[j]==a[j] if mask&1<<j else y[j]<=0 and y[j]-a[j]+4*Q in (0,1)
                    check(ok,'penalty')
                v = min(Q,max([0]+[x for j,x in enumerate(a) if mask&1<<j]))
                check((r['v_q24'],r['u_q24'])==(v,Q-v),'threshold')
                check(r['selected']==pick(a,mask),'integer policy')
                check(f['selected'][mask]==pick(scores,mask,True),'float policy')
                diff += int(f['selected'][mask]!=r['selected'])
    check(diff==out['changed'],'decision changes')
    t = out['synthetic']
    check((t['native_cases'],t['arithmetic_cases'],t['all_mask_domain_refusals'])==(2704,456976,64),'synthetic')
    b = t['boundary']
    x = struct.unpack('<f',struct.pack('<I',b['fp32_bits']))[0]
    check(x<f32(.04) and round(x*Q)==M==b['q24'],'binary32 counterexample')
    print('checked 192 routes', 'including independent affine replay' if args.inputs else 'from recorded scores')


if __name__ == '__main__':
    main()
