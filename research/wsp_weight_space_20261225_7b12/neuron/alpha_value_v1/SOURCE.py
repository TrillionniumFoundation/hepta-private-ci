"""Frozen private-input alpha compiler launcher; no dependency installation."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[name]='1'
import gzip
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
PROTOCOL = json.loads('{"artifacts":["SUMMARY.json","RESULT.json","HEAD_ROOT0.private.json.gz","HEAD_ROOT1.private.json.gz","HEAD_ROOT2.private.json.gz"],"coefficients":"exact Fraction, no gradient or belief-selected fitting","cost_per_inclusive_decision":"1/100","depth":2,"dimensions":33,"eta":"84307385024375687/72057594037927936","first_world":{"bytes":9385,"file":"worlds/development_000.json.gz","sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"},"full_177_quality_or_global_NDU_claim":false,"input_archive":{"bytes":198547,"sha256":"3bb0e31e19ee69086274b3be48461d03fba69dc7c21289189ca006759c8cc0eb"},"input_manifest":{"bytes":1049,"sha256":"36fce43583ad00946b61a31864b16a5b61b4e2367c199e0b4f1662c21f4f020e"},"lambda_hinge":"5","limits":{"AS":2147483648,"CPU_hard":260,"CPU_soft":240,"Fraction_bits":65536,"artifact":4194304,"nodes_per_root":4096,"vectors_per_node":4096,"vectors_per_root":16384,"wall":300},"model":{"bytes":172222,"sha256":"da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"},"no_new_256_reads":true,"no_new_worlds":true,"original_risk_contract":{"bytes":5311,"sha256":"d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe"},"pruning":"only exact duplicate vectors within the same root action","reference_law":"exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference","request_id":"wsp25-7b12-alpha33-two-step-v1","roots":[{"label":"initial","state":0},{"label":"pending","state":1},{"label":"broken","state":5}],"schema":"hepta-alpha33-two-step-contract-v1","source_files":{"CONTRACT.zh.md":{"bytes":3457,"sha256":"70d9f1003f412898c4a240df6a88c255ed293aca3e2c5180eba7593c2b2ab237"},"MATHEMATICS.zh.md":{"bytes":3960,"sha256":"11441b7e592b6fd3f2850bb64bae3c4da11ce1704e01b082fd3a19ef2f3ea92d"},"compiler.py":{"bytes":10591,"sha256":"a7701dfe2cc87de84a47e01c1d39f9fe5f71bd298dbfb018008462c67001cb60"},"freeze.py":{"bytes":6280,"sha256":"12130b1adf8bb36db13ba5885c3d09704db8225957f9f798e530d5e6adcda2a1"},"launcher.py.in":{"bytes":2660,"sha256":"e66b4898adf587053656c7059ab62abdd469f156178ec5d549153e4e67248ed7"},"runner.py":{"bytes":9168,"sha256":"1040f6de2f4816a940f92d4489d49e07823182f37d3831e94b91674bfbb5ed0e"}},"source_method_is_new_architecture":true,"status_at_freeze":"no alpha compilation or Bayes qualification executed","target_tick":6,"tests_per_root":["33 simplex vertices","uniform","same reference posterior from original history"]}\n')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap():
    started = False
    try:
        source = Path('../inputs/ALPHA_INPUT.private.zip')
        assert not source.is_symlink() and source.stat().st_size<=4*1024**2
        raw = source.read_bytes()
        assert pin(raw) == PROTOCOL['input_archive']
        folder = Path('.alpha_stage');folder.mkdir(exist_ok=False)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.infolist())<=16 and sum(x.file_size for x in archive.infolist())<=8*1024**2
            metadata = archive.read('MANIFEST.json')
            assert pin(metadata) == PROTOCOL['input_manifest']
            manifest = json.loads(metadata)['files']
            assert set(archive.namelist()) == set(manifest)|{'MANIFEST.json'}
            for name,expected in manifest.items():
                path = Path(name);assert not path.is_absolute() and '..' not in path.parts
                body = archive.read(name);assert pin(body)==expected and len(body)<=4*1024**2
                target = folder/path;target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as stream:stream.write(body);stream.flush();os.fsync(stream.fileno())
        sys.path.insert(0,str((folder/'code').resolve()))
        import runner
        started = True
        return runner.main(PROTOCOL,folder)
    except BaseException as error:
        if not started:
            result = dict(schema='hepta-alpha33-bootstrap-failure-v1',completed=False,
                error=repr(error),actual_scientific_compilations=0,new_Actor_calls=0,new_gradients=0,new_worlds=0)
            for name in ('SUMMARY.json','RESULT.json'):
                with Path(name).open('xb') as stream:stream.write((json.dumps(result)+'\n').encode());stream.flush();os.fsync(stream.fileno())
            for index in range(3):
                with Path('HEAD_ROOT'+str(index)+'.private.json.gz').open('xb') as stream:
                    stream.write(gzip.compress(b'{"completed":false,"not_started":true}\n',mtime=0));stream.flush();os.fsync(stream.fileno())
        print(json.dumps(dict(bootstrap_or_uncaught_worker_error=repr(error),worker_started=started)),flush=True)
        return 1


if __name__ == '__main__':sys.exit(bootstrap())
