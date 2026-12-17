"""Bounded cleanup of one exclusively owned Popen; never masks the first error.

Reaping this PID does not prove descendant quiescence or artifact compensation.
The caller retains both the original failure and this separate cleanup record.
"""

import subprocess
import time


def cleanup_owned(client, terminate_seconds=2, kill_seconds=5):
    started = time.monotonic()
    result = {'pid':client.process.pid,'actions':[],'errors':[],
              'reaped':False,'descendant_quiescence_claimed':False,
              'artifact_compensation_claimed':False}
    process = client.process
    try:
        if process.poll() is None:
            result['actions'].append('terminate')
            try:
                process.terminate()
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=terminate_seconds)
            except subprocess.TimeoutExpired:
                result['actions'].append('kill_after_term_timeout')
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                process.wait(timeout=kill_seconds)
        else:
            process.wait(timeout=0)
        result['reaped'] = True
        result['returncode'] = process.returncode
    except BaseException as error:
        result['errors'].append(f'process cleanup: {type(error).__name__}: {error}')
        result['returncode'] = process.returncode
    for name in ('stdin','stdout'):
        stream = getattr(process,name,None)
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                result['errors'].append(f'{name} close: {type(error).__name__}: {error}')
    for name in ('selector','errors'):
        resource = getattr(client,name,None)
        if resource is not None:
            try:
                resource.close()
            except BaseException as error:
                result['errors'].append(f'{name} close: {type(error).__name__}: {error}')
    result['elapsed_seconds'] = time.monotonic()-started
    return result
