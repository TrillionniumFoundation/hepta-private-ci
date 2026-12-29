"""Verify V2 actual summary bytes and run the supplied reader tests against preserved blobs."""
import sys, subprocess, unittest, types, json
from pathlib import Path
from tempfile import TemporaryDirectory
from ..main_delta11_20261229.check import blob,check
from ..main_delta13_20261229.check import read,identity
from ..main_delta16_20261229.check import inventory
HEAD="e43746e4d1ed057b89f56cc3e7b673c21e9209c2"
BASE="d12ee8dcb37b003bf3f100e4e1816e70f17cbf84"
DOC=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta19_20261229"

def run(root,old):
    src=read(DOC/"SOURCES.json")
    n=inventory(root,src,BASE,HEAD,3,13)
    prior=src['prior']
    code=(root/prior['dir']).parents[2]
    sys.path.insert(0,str(code))
    import assessment_summary_v2_tests as suite
    reader=suite.reader
    check(Path(reader.__file__).resolve()==code/'assessment_summary_v2.py',"reader source")
    check(reader.CONTRACT_COMMIT==prior['rev'] and reader.PREFIX==prior['dir']+'/',"fixture")
    files=['ASSESSMENT.json','ACTOR_EVALUATION.npz']
    def only_git(cmd,*,cwd):
        check(cwd==root and cmd[:2]==['git','show'] and len(cmd)==3,"command")
        for file in files:
            if cmd[2]==prior['rev']+':'+prior['dir']+'/'+file:
                return blob(old,prior['dir']+'/'+file,prior['files'][file])
        raise ValueError('not an assessment fixture')
    suite.subprocess=types.SimpleNamespace(run=subprocess.run,check_output=only_git)
    tests=unittest.defaultTestLoader.loadTestsFromModule(suite)
    r=unittest.TextTestRunner().run(tests)
    check(r.wasSuccessful() and not r.skipped and r.testsRun>=10,"summary cases")
    with TemporaryDirectory() as tmp:
        out=Path(tmp)/"out"
        a,b=[str(old/prior['dir']/name) for name in files]
        result=subprocess.run([sys.executable,'-B',reader.__file__,'--assessment',a,
            '--actor-evaluation',b,'--output-dir',str(out)],capture_output=True,check=True)
        f=out/'SUMMARY_V2.json'
        v=read(f)
        check(json.loads(result.stdout)==v and identity(f)==identity(suite.EVIDENCE/'actual_run/output'/f.name),"summary")
        check(read(out/'RUN_RECEIPT_V2.json')['scientific_executions']==0,"reader")
        return dict(commit=HEAD,changes=13,bytes=n,offline_fixture_commit=prior['rev'],
            upstream_tests_passed=r.testsRun,summary_sha256=identity(f),raw_passed=v['source_all_raw_primary_gates_passed'],
            heldout=v['heldout'],known=v['known_regression'],joint=v['combined'],inference=0)

if __name__=='__main__':
    print(json.dumps(run(*[Path(p).resolve() for p in sys.argv[1:]]),indent=2))
