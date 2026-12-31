"""Verify the fixed program and aggregate ledgers. Full replay requires the original local data."""
from pathlib import Path
from fractions import Fraction as F
import json,subprocess,sys,argparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from extract import MODES,N,sha
from run import verify,SYSTEMS
from markers import test

def manifest():
    lines=(D/'SHA256SUMS').read_text().splitlines()
    for line in lines:
        digest,name=line.split('  ')
        file=(D/name).resolve()
        assert file.parent==D and sha(file.read_bytes())==digest
    return len(lines)

def file(name):
    return json.loads((D/name).read_bytes())

def consistency():
    a=file('RESULTS.json')
    c=file('REQUIRED.json')
    p=file('PROFILE.json')
    assert a['frozen']==c['original_freeze']==verify()
    assert a['n']==p['rows']==c['n']==N
    markers=a['arithmetic_markers']
    assert sum(markers['validation'].values())==markers['markers']
    assert sum(markers['counts'].values())==N
    assert sum(markers['steps_on_valid'].values())==markers['complete']
    for m in MODES:
        assert sum(p['lengths'][m]['distribution'].values())==N
        for i in range(3):
            cert=markers[m]['valid_subsequence'][i]
            assert cert<=a['actual'][m]['dag']['cumulative'][i]
            for k in ('actual','cyclic_control'):
                row=a[k][m]
                cases=[row[s]['cumulative'][i] for s in SYSTEMS]
                assert cases==sorted(cases)
                for s in SYSTEMS:
                    assert sum(row[s]['first'][:i+1])==row[s]['cumulative'][i]
                    assert row[s]['miss']+sum(row[s]['first'])==N
            for s in SYSTEMS:
                z=a['transitions_vs_rotation'][m][s][i]
                assert sum(z.values())==N
                assert z['both']+z['reference_only']==a['actual'][m][s]['cumulative'][i]
                assert z['both']+z['rotated_only']==a['cyclic_control'][m][s]['cumulative'][i]
    for data in c['curves'].values():
        for row in data:
            hit=row['right_if_chosen_by_oracle']
            assert hit<=row['nonempty']<=N
            assert F(row['uniform_permutation_expected'])*N==F(row['no_fixed_index_expected'])*(N-1)+hit
            assert F(row['no_fixed_index_difference'])==hit-F(row['no_fixed_index_expected'])
    return a['frozen']

def run(args,name):
    raw=subprocess.check_output([sys.executable,'-IB',D/args[0],*args[1:]])
    assert raw==(D/name).read_bytes(),name

def main(folder=None,synthetic=False):
    assert test()
    files=manifest()
    frozen=consistency()
    if synthetic:run(['check.py'],'SYNTHETIC.json')
    if folder:
        run(['run.py','inventory',folder],'PROFILE.json')
        run(['run.py','diagnose',folder],'RESULTS.json')
        run(['coverage.py',folder],'REQUIRED.json')
    print(json.dumps(dict(files=files,rows=N,real_replay=bool(folder),synthetic=synthetic,freeze=frozen),
                     sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    p=argparse.ArgumentParser()
    p.add_argument('folder',nargs='?',type=Path)
    p.add_argument('--synthetic',action='store_true')
    opts=p.parse_args()
    main(opts.folder,opts.synthetic)
