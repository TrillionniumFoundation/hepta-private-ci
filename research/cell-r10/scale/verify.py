"""Standard-library validation of saved measurements and input-level invariants."""
import csv,struct,hashlib,json,sys
from pathlib import Path
from analyze import report,csv_text
from score_online import results
from score_roles import compute
HERE=Path(__file__).resolve().parent
def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def verify(folder):
    assert __debug__
    if folder==HERE:
        for manifest in ('prediction.sha256','local.sha256','role.sha256'):
            for r in (folder/manifest).read_text().splitlines():
                h,key=r.split()
                assert checksum(folder/key)==h,key
    for r in (HERE/'inputs.sha256').read_text().splitlines():
        h,key=r.split()
        assert checksum(HERE/key)==h,key
    build=json.loads((folder/'build.json').read_text())
    for task in ('wiki','ins'):
        path=folder/(task+'.truth')
        assert build['files'][path.name]['sha']==checksum(path)
        gold=list(csv.DictReader((HERE.parent/'transfer'/(task+'test-utility.csv')).read_text().splitlines()))
        parsed=list(struct.iter_unpack('BBB',path.read_bytes()))
        assert all(0<=j<32 and p in (0,1)and hit in (0,1)and(p or j==0)for j,p,hit in parsed)
        assert [50*h-p for j,p,h in parsed]==[int(x['newfit'])for x in gold]
        profile=build['tasks'][task]
        assert len(parsed)==profile['n'] and profile['hits']==sum(z for j,p,z in parsed)
        assert profile['paid']==sum(p for j,p,z in parsed) and profile['error']<1e-10
        assert hashlib.sha256(b''.join(bytes([j,p])for j,p,z in parsed)).hexdigest()==profile['response_sha']
    checks=report(folder)
    checks['roles_summary.csv']=compute(folder)
    checks['online_scores.csv']=csv_text(results(folder))
    for name,data in checks.items():
        assert (folder/name).read_text()==data,name
    print('OK: per-item utility, decisions, exact ledgers, latency decomposition, held-out predictions')
if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve()if len(sys.argv)>1 else HERE)
