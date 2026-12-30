"""Read-only identity and paired trial verification. No device commands."""
from prepare import HERE,sha,need,json,materialize,desktop
import tempfile
from pathlib import Path

def confirm(build):
    for k,v in json.loads((HERE/'FROZEN.json').read_bytes()).items():
        need(sha((HERE/k).read_bytes())==v)
    with tempfile.TemporaryDirectory() as t:
        root=Path(t)
        materialize(root,True)
        need(build['source']=={k.name:sha(k.read_bytes()) for k in root.iterdir()})
    need(set(build['staging_sources'])=={'Pair.java','prepare.py'})
    for k,v in build['staging_sources'].items():need(sha((HERE/k).read_bytes())==v)
    need(build['package']=='lab.hepta.eye' and build['test_only'] and not build['permissions'])
    need(all(build[k]==0 for k in ('activities','services','receivers','providers','external_actions')))
    need(not build['launcher'] and not build['key_material_retained'])
    need(len(build['classes'])==15 and build['authority']=='DENY_ALL')
    need(build['signature_schemes_verified']==['v2','v3'])

def check(matrix):
    stats=matrix['stats']
    need(len(stats)==15 and all(len(r)==13 for r in stats))
    need(stats[:7]==stats[7:14])
    need(stats[0][1]==8 and stats[0][5]==19 and stats[6][5]==6)
    need(stats[1]==[296,296,0,296,5768,20,80,64,2960,296,0,1248,296])
    need(stats[2][1:4]==[7,0,7] and stats[14][1:4]==[3,1,3])
    need(stats[3][1:4]==[1,7,8] and stats[4][1:4]==[0,8,8])
    need(stats[5][10]==8)
    need(all(r[1]==r[12] for r in stats))
    return dict(n=sum(r[0] for r in stats),taps=sum(r[4] for r in stats),
        strict=sum(r[1] for r in stats),wrong=sum(r[2] for r in stats))

def main():
    build=json.loads((HERE/'BUILD.json').read_bytes())
    confirm(build)
    a=json.loads((HERE/'ART.json').read_bytes())
    need(a['apk_sha256']==build['apk_sha256'] and a['code']==-1)
    need(a['installed_digest_checks']==2 and a['test_runtime'] and a['pre_absent'] and a['post_absent'])
    u=a['hepta']
    need(u['ok'] and u['schema']=='hepta.lab.pixel-pair.v1' and u['authority']=='DENY_ALL')
    need(u['external_actions']==0 and not u['system_input'])
    m=desktop()
    need(m==json.loads((HERE/'SWING.json').read_bytes())==u['matrix'])
    print(check(m))
if __name__=='__main__':main()
