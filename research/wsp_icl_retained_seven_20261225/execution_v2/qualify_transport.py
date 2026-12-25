"""Bounded transport failure checks; no network or model execution."""
from email.message import Message
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import time
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


def main():
    spec = importlib.util.spec_from_file_location('isolated_icl_prepare', ROOT / 'prepare.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    body = b'fixed public input\n'
    item = {'path': 'inputs/example.bin', 'bytes': len(body),
            'url': 'https://example.invalid/frozen-input',
            'sha256': hashlib.sha256(body).hexdigest()}
    cases = [('two503_then_success', [503, 503, body], None, 3, True),
             ('retry_after_outside_budget', [503], '61', 1, False),
             ('permission_failure_not_retried', [403], None, 1, False),
             ('three503_exhausted', [503, 503, 503], None, 3, False),
             ('content_hash_failure_not_retried', [b'X' * len(body)], None, 1, False)]
    results = []
    for name, sequence, retry_after, expected_calls, success in cases:
        with tempfile.TemporaryDirectory(prefix='wsp-icl-transport-') as directory:
            module.WORK = Path(directory)
            module.START = time.monotonic()
            module.RECORD = {'download_attempts': []}
            responses = iter(sequence)
            sleeps = []
            calls = []

            def request(*args, **kwargs):
                calls.append(1)
                answer = next(responses)
                if isinstance(answer, int):
                    headers = Message()
                    if retry_after is not None:
                        headers['Retry-After'] = retry_after
                    raise urllib.error.HTTPError(item['url'], answer, 'frozen injected status', headers, None)
                return io.BytesIO(answer)

            observed = False
            error = None
            with patch.object(module.urllib.request, 'urlopen', request), patch.object(module.time, 'sleep', sleeps.append):
                try:
                    answer = module.fetch(item, Path(directory))
                    assert answer['sha256'] == item['sha256']
                    observed = True
                except (urllib.error.HTTPError, AssertionError, RuntimeError) as exc:
                    error = type(exc).__name__
            assert observed is success and len(calls) == expected_calls
            assert len(module.RECORD['download_attempts']) == expected_calls
            assert all(0 <= delay <= 30 for delay in sleeps)
            if success:
                assert (Path(directory) / item['path']).read_bytes() == body
            else:
                assert not (Path(directory) / item['path']).exists()
            if name == 'retry_after_outside_budget':
                assert sleeps == [] and error == 'RuntimeError'
            results.append({'case': name, 'mock_requests': len(calls), 'published_input': observed,
                            'simulated_backoffs': sleeps, 'error_type': error, 'qualified': True})
    result = {'schema': 'hepta-icl-transport-qualification-v2',
              'prepare_sha256': hashlib.sha256((ROOT / 'prepare.py').read_bytes()).hexdigest(),
              'cases': results, 'actual_network_requests': 0, 'model_executions': 0,
              'gradient_updates': 0, 'dependency_installs': 0}
    (ROOT / 'TRANSPORT_QUALIFICATION.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'qualified_cases': len(results), 'actual_network_requests': 0, 'model_executions': 0}))


if __name__ == '__main__':
    main()
