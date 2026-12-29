"""Optional linkage to original workspace. Never launch a build, replay or network request."""
import base64, hashlib, json, lzma, re, runpy
from pathlib import Path
HERE = Path(__file__).resolve().parent
WORK = HERE.parent
H = lambda x:hashlib.sha256(x).hexdigest()


def need(flag, why):
    if not flag:
        raise ValueError(why)


def projection():
    lib = runpy.run_path(str(WORK/'bind146/verify.py'))
    oid, tree = lib['oid'], lib['git_tree']
    proof, history, _ = lib['envelope']()
    idx = lib['replay'](proof['index'], history)['keep144']
    parent, root = lib['TIP']
    for tag in ('select154','batch157','order165','resume174'):
        r = json.loads((WORK/(tag+'-published.json')).read_bytes())
        need(r['parent']==parent and r['ancestor']==root and r['dest']==r['after'], 'history')
        (path, value), = r['files']
        need(idx[path][0]=='100644', 'normal file')
        idx[path]=['100644',value,1]
        parent, root=r['dest'],tree(idx)
        need(root==r['tree'],tag)
    directory='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
    ancestors={''}|{str(p) for p in Path(directory+'directory.rs').parents if str(p)!='.'}
    small,folded={},{}
    for p,v in idx.items():
        if p.rpartition('/')[0] in ancestors:
            small[p]=v
        else:
            parts=p.split('/')
            n=next(i for i in range(1,len(parts)) if '/'.join(parts[:i]) not in ancestors)
            folded.setdefault('/'.join(parts[:n]),{})['/'.join(parts[n:])]=v
    for p,d in folded.items():
        small[p]=['40000',tree(d),sum(v[2] for v in d.values())]
    need(tree(small)==root,'compact parent tree')
    code={}
    for name in ('tests.rs','transport.rs','directory_wait.rs','directory_deadline_tests.rs'):
        b=(WORK/'disc137'/name).read_bytes()
        need(oid('blob',b)==idx[directory+name][1],name)
        code[name]=b.decode()
    for n in ('before.rs','directory.rs','probe.py','historical.json'):
        need((WORK/'first154-evidence'/n).read_bytes()==(HERE/n).read_bytes(),n)
    for local, remote in [('first175.zb64','first175.zb64'),('formatted.rs','formatted.rs'),
                          ('launcher.txt','run.py'),('sqlite.json','sqlite.json')]:
        need((HERE/local).read_bytes()==(WORK/'announce175'/remote).read_bytes(),local)
    need((WORK/'redo148/report164.zb64').read_bytes()==(HERE/'report164.zb64').read_bytes(),'164')
    launch=(WORK/'runs/rog-s175plan.py').read_bytes()
    need(H(launch)=='33cafe2bd3e01d4289977b1583ff6a3f8e319a721153595904e8197186b47820'
         and launch.endswith((HERE/'launcher.txt').read_bytes()),'actual launcher')
    proof=(WORK/'logs/rog-s175plan-succeeded.json').read_bytes()
    need(H(proof)=='ce19f47ed22dc3336f317a0227b2d159019ade61edb5e5216d6344f4f3d16d69','actual plan')
    need((WORK/'logs/rog-s175rawfirst-succeeded.json').read_bytes()==(HERE/'collect.json').read_bytes(),'collection')
    for tag, row in [('s175plan',json.loads(proof)),('s175rawfirst',json.loads((HERE/'collect.json').read_bytes()))]:
        need(row['job_id']==(WORK/f'runs/rog-{tag}.job').read_text().strip(),tag)
    h = json.loads(proof)
    h['output']=re.sub(r'<HOME>/work/[^ )\n]+/r4/step175-plan/', '<TEST>/', h['output'])
    need('<HOME>' not in h['output'], 'redaction')
    hist=json.loads((HERE/'historical.json').read_bytes())
    budget=(WORK/'discovery124/budget.json').read_bytes()
    need(H(budget)==hist['budget_sha256'],'earlier table')
    traces={}
    for group in ['desktop/final-B','rog/final-B','desktop/sampling-sync','rog/sampling-sync']:
        for case in json.loads(budget)[group]['cases']:
            raw=(WORK/'discovery124'/case['log']).read_bytes()
            need(H(raw)==case['sha256'],'earlier log source')
            p='cell_rendezvous_timing_event '
            traces[H(raw)]=[line for line in raw.decode().splitlines()
                            if line.startswith(p) and 'kind=Some(2)' in line]
    need(len(traces)==12,'archived traces')
    return dict(parent=parent,root=root,index=small,code=code,draft=(WORK/'announce175/directory.rs').read_text(),
                launcher_sha256=H(launch),outer_sha256=H(proof),observations=h,older_events=traces)


def decode():
    return json.loads(lzma.decompress(base64.b64decode((HERE/'source.xz64').read_bytes().strip(),validate=True)))


if __name__=='__main__':
    need(decode()==projection(),'projection correspondence')
    print('workspace correspondence OK')
