"""Call the unchanged official weightcode.application.cli:main exactly once."""
import contextlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys


def operation(req,out):
    for manifest in req['input_manifests']:
        data = json.loads(guard.checked(manifest))
        for record in data['records']:
            if record['path'].startswith('hf/'):
                source = Path(manifest['payload_root'])/record['path']
                dest = out/'official'/'downloads'/record['path']
                dest.parent.mkdir(parents=True,exist_ok=True)
                assert not dest.exists(); shutil.copyfile(source,dest)
                assert guard.identity(dest) == {k:record[k] for k in ('bytes','sha256')}
    args = ['--threads','4','reproduce','scan','--out',str(out/'official'),'--scan-dir',req['scan_root']]
    assert args == req['official_args']
    with (out/'OFFICIAL.stdout').open('x') as stdout,(out/'OFFICIAL.stderr').open('x') as stderr:
        with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
            from weightcode.application.cli import main as official_main
            code = official_main(args)
    summaries = list((out/'official'/'runs').glob('*/result.json'))
    assert len(summaries)==1
    raw = summaries[0].read_bytes(); summary = json.loads(raw)
    assert code == 0 and summary['matches_paper'] is True
    assert summary['n_weights']==803975 and summary['replay']['n_changed']==257
    assert summary['replay']['exact'] is True
    assert summary['replay']['child_sha256']=='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
    assert summary['test_sha256']=='32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a'
    assert summary['new']['n']==2568 and summary['old']['n']==1000
    assert summary['new']['em_base']==0 and summary['new']['em_child']==2563/2568
    assert summary['old']['em_base']==996/1000 and summary['old']['em_child']==996/1000
    return {'exit_code':code,'result':{'relative_path':summaries[0].relative_to(out).as_posix(),**guard.identity(summaries[0])},
            'original_test_and_child_identity_gates_preserved':True,
            'scope':'kept program replay and held-out evaluation, not LLM synthesis or a new training comparison'}


if __name__=='__main__':
    request = json.loads(Path(sys.argv[1]).read_bytes())
    path = Path(request['guard_path']); raw = path.read_bytes()
    import hashlib
    assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}==request['guard']
    spec = importlib.util.spec_from_file_location('hepta_replay_guard',path)
    guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)
    sys.exit(guard.execute(sys.argv[1],__file__,operation))
