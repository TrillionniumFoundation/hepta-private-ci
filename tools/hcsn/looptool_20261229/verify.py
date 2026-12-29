"""Verify committed counts, digests, bundled paths and the repeated forward chain."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from .build import NAME,ASSETS,MODULES,HERE,sha


def require(value):
    if not value:
        raise ValueError('inconsistent audit')


def verify(report,archive):
    def read(name):
        return json.loads((report/(name+'.json')).read_bytes())
    s,m,c,t,p=map(read,['SIX','MUTATION','CLI','REFERENCE','PACKAGE'])
    require(s['indexed']==s['physical']==s['dictionary']==m['restored_paths'])
    require(s['compact_mismatch']==s['dense_mismatch']==0 and s['tensors']==208)
    require(s['coverage']==s['dense_coverage'] and len(s['coverage'])==6)
    require(m['initial']==s['active_sha256'] and m['rollback'] and m['insert_delete_exact'])
    require(s['panel']['keys']==m['keys']==21967 and s['panel']['programs']==m['queries']==9313)
    require(s['capacity']==24552 and s['frame_bytes']==3083+12*m['keys'])
    for name,rec in s['coverage'].items():
        require(rec['equal_all_facts']==rec['n'] and not rec['outside'])
        require(m['namespaces'][name]['outside']==0 and m['namespaces'][name]['affected']>0)
    require(sum(u['attempts'] for u in s['compact_steps'])==s['dense']['attempts'])
    for a,b in zip(s['compact_steps'],s['dense']['steps'],strict=True):
        require(a['hits']==b['answered'] and a['attempts']==b['attempts'] and
                max(a['max_bit_error'],b['max_deviation'])<.03)
    require(t['status']=='ok' and t['capacity']==s['capacity'] and t['exact_rollback'])
    require(c['initial']==t['base']['active_sha256'] and c['restored'] and c['stale_rejected'])
    require(p['sha256']==sha(archive.read_bytes()) and p['zip_bytes']==archive.stat().st_size)
    with ZipFile(archive) as z:
        files={n.removeprefix(NAME+'/'):z.read(n) for n in z.namelist()}
        require(len(files)==len(z.namelist())==p['files'] and
                all(n.startswith(NAME+'/') for n in z.namelist()))
        require(sum(map(len,files.values()))==p['unpacked_bytes'])
    expected=dict(ASSETS)
    expected.update({'tools/hcsn/'+k:v for k,v in MODULES.items()})
    for k in ('bank.py','dense.py','session.py'):
        expected['tools/hcsn/looptool_20261229/'+k]=sha((HERE/k).read_bytes())
    for k in ('loop.py','check.py'):
        expected[k]=sha((HERE/k).read_bytes())
    for k in ('demo.json','batch.json','REFERENCE.json','START_ZH.md'):
        expected[k]=sha((report/k).read_bytes())
    text=files.pop('SHA256SUMS')
    require(expected=={k:sha(v) for k,v in files.items()})
    require(text==''.join(f'{expected[k]}  {k}\n' for k in sorted(expected)).encode())
    return dict(namespaces=6,keys=m['keys'],distinct=m['queries'],attempts=s['dense']['attempts'],
                original_rows=sum(v['n'] for v in s['coverage'].values()),
                rows_completed=sum(v['completed'] for v in s['coverage'].values()),
                all_paths_equal=True,closed_under_undo=True,package_sha256=p['sha256'],
                files_checked=len(expected))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('archive',type=Path)
    print(json.dumps(verify(**vars(parser.parse_args())),sort_keys=True,indent=2))
