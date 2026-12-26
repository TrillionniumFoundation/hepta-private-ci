"""Run the unchanged, fixed-seed official synthetic demo once; no native-task claim."""
import contextlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys


def operation(req,out):
    original = Path(req['original_entry']['path'])
    guard.checked(req['original_entry'])
    args = [str(original),'--output',str(out/'official')]
    assert args == req['official_args']
    old_argv = sys.argv
    try:
        sys.argv = args
        with (out/'OFFICIAL.stdout').open('x') as stdout,(out/'OFFICIAL.stderr').open('x') as stderr:
            with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                runpy.run_path(str(original),run_name='__main__')
    finally:
        sys.argv = old_argv
    path = out/'official'/'report.json'
    report = json.loads(path.read_bytes()); selection = report['selection']
    assert report['example']=='synthetic-mechanics-only'
    assert report['feedback_count']==75 and report['query_count']==150
    assert report['llm_calls']==0 and report['backpropagation_steps']==0
    assert report['native_reload_max_error']==0
    assert selection['status']=='updated' and selection['recipe']=='output_lambda0.1_radius1.0'
    assert selection['changed_parameters']==128 and len(selection['trials'])==13
    assert selection['feedback_count']==75 and selection['query_outcomes_used'] is False
    files = {}
    for name in ('original.npz','updated.npz','feedback.npz','report.json'):
        files[name] = guard.identity(out/'official'/name)
    return {'scope':'fixed planted synthetic mechanics demo, not four-native rerun or matched-Adam study',
            'original_script_unchanged':True,'outputs':files,'selection_recipe':selection['recipe'],
            'finite_difference_is_present':True,'model_autograd_steps':0,
            'historical_output_parameter_hash_available':False,'historical_bitwise_parameter_match_claimed':False}


if __name__=='__main__':
    request = json.loads(Path(sys.argv[1]).read_bytes())
    path = Path(request['guard_path']); raw = path.read_bytes()
    import hashlib
    assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}==request['guard']
    spec = importlib.util.spec_from_file_location('hepta_replay_guard',path)
    guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)
    sys.exit(guard.execute(sys.argv[1],__file__,operation))
