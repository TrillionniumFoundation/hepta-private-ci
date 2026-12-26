"""One new storage-boundary regression; no child or model execution."""
from pathlib import Path
import errno
import hashlib
import importlib.util
import json
import platform
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def check_freeze():
    f=json.loads((ROOT/'freeze.json').read_text())
    for path,ident in f['files'].items():
        raw=(ROOT/path).read_bytes()
        assert len(raw)==ident['bytes'] and hashlib.sha256(raw).hexdigest()==ident['sha256'],path
    return f

def main():
    frozen=check_freeze()
    out=ROOT/'regression_run_01'
    out.mkdir(exist_ok=False)
    rows=[]
    for name,path in [('v2',ROOT.parent/'collector_v2/collector.py'),('v2_1',ROOT/'collector.py')]:
        module=load('collector_'+name,path)
        collector=module.Collector(out/name)
        with patch.object(Path,'mkdir',side_effect=OSError(errno.ENOSPC,'injected case mkdir failure')):
            with patch.object(module.subprocess,'Popen',side_effect=AssertionError('must not spawn')) as spawn:
                try:
                    collector.run('case_io_failure',[sys.executable,'-c','raise SystemExit(0)'])
                except BaseException as exc:
                    run_error=type(exc).__name__
                else:
                    raise AssertionError('directory creation unexpectedly succeeded')
                assert spawn.call_count==0
        try:
            result=collector.finish('Only injected case-directory creation; no actual child launched')
        except module.EvidenceStorageError as exc:
            blocked=True
            completed=None
        else:
            blocked=False
            completed=result['all_expected_outcomes']
        rows.append({'version':name,'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                     'injection':'ENOSPC at case.mkdir before Popen','run_exception':run_error,
                     'child_launches':0,'storage_failed':collector.storage_failed,
                     'finish_blocked':blocked,'completed_all_expected_outcomes':completed})
    assert rows[0]['run_exception']=='OSError'
    assert rows[0]['finish_blocked'] is False and rows[0]['completed_all_expected_outcomes'] is True
    assert rows[1]['run_exception']=='EvidenceStorageError'
    assert rows[1]['storage_failed'] is True and rows[1]['finish_blocked'] is True
    assert not (out/'v2_1/campaign.json').exists()
    assert check_freeze()==frozen
    summary={'schema':'pft-collector-case-mkdir-regression-v1','all_passed':True,
             'scope':'One injected storage timing in retained v2 and new v2.1; no whole native rerun',
             'model_calls':0,'native_image_loads':0,'child_launches':0,
             'frozen_sources_match_before_after':True,'python':sys.version,'platform':platform.platform(),
             'rows':rows}
    (out/'summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps(summary,sort_keys=True))

if __name__=='__main__':main()
