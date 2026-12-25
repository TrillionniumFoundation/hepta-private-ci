"""Reuse exactly qualified installed dependencies; never install or mutate."""
import importlib.metadata
import sys,time

def check():
    started=time.monotonic();wanted={'numpy':'2.3.5','threadpoolctl':'3.6.0'};observed={}
    for name in wanted:
        try:observed[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:observed[name]=None
    matched=observed==wanted
    return dict(completed=matched,wanted=wanted,observed=observed,python=sys.version,
        install_attempts=0,global_environment_changed=False,task_environment_changed=False,
        fixed_profile_file_limit_not_relaxed=True,wall_seconds=time.monotonic()-started,
        failure_reason=None if matched else 'exact installed dependency versions unavailable; no model work or entropy permitted')
