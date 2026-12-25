"""Reuse of the previously qualified newline-JSON stdio MCP transport.

Client/digest/encoded follow the prior isolated shadow protocol. The successor
uses bounded owned-process cleanup so an original tool refusal is retained.
"""
import hashlib
import json
import os
import selectors
import subprocess
import time

from owned_cleanup import cleanup_owned

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encoded(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True, allow_nan=False).encode()

class Client:
    def __init__(self, binary, policy, fixtures, output, number, transcript, tool_timeout_seconds=45):
        assert 45 <= tool_timeout_seconds <= 420
        self.tool_timeout_seconds = tool_timeout_seconds
        self.transcript = transcript
        self.number = number
        self.serial = 0
        self.buffer = bytearray()
        self.successful_tools = set()
        self.errors = (output / f'stdio-session-{number}.stderr').open('wb')
        env = os.environ.copy()
        env['TOKIO_WORKER_THREADS'] = '2'
        self.process = subprocess.Popen(
            [str(binary), 'mcp', '--path', str(fixtures), '--runtime-config', str(policy)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors,
            cwd=fixtures, env=env, start_new_session=True,
        )
        os.set_blocking(self.process.stdout.fileno(), False)
        self.selector = selectors.DefaultSelector()
        self.selector.register(self.process.stdout, selectors.EVENT_READ)
        try:
            self.server = self.rpc('initialize', {
                'protocolVersion': '2026-07-28', 'capabilities': {},
                'clientInfo': {'name': 'hepta-wsp-shadow-qualification', 'version': '1'},
            })['result']
            self.notify('notifications/initialized')
        except BaseException:
            self.transcript.append({'initialization_cleanup': cleanup_owned(self),
                                    'session': self.number})
            raise

    def notify(self, method):
        self.process.stdin.write(encoded({'jsonrpc': '2.0', 'method': method}) + b'\n')
        self.process.stdin.flush()

    def receive(self, request_id, deadline):
        while time.monotonic() < deadline:
            while b'\n' in self.buffer:
                line, _, rest = self.buffer.partition(b'\n')
                self.buffer = bytearray(rest)
                if not line:
                    continue
                response = json.loads(line)
                if response.get('id') == request_id:
                    return response
            if not self.selector.select(max(0, deadline - time.monotonic())):
                break
            chunk = os.read(self.process.stdout.fileno(), 65536)
            if not chunk:
                raise RuntimeError(f'owned stdio runtime closed: {self.process.poll()}')
            self.buffer.extend(chunk)
            if len(self.buffer) > 4 * 1024 * 1024:
                raise RuntimeError('stdio response exceeds the qualification byte ceiling')
        raise TimeoutError('owned stdio MCP response exceeded its declared RPC deadline')

    def rpc(self, method, params):
        self.serial += 1
        request = {'jsonrpc': '2.0', 'id': self.serial, 'method': method, 'params': params}
        raw = encoded(request)
        started = time.monotonic()
        self.process.stdin.write(raw + b'\n')
        self.process.stdin.flush()
        timeout_seconds = self.tool_timeout_seconds if method == 'tools/call' else 45
        response = self.receive(self.serial, started + timeout_seconds)
        retained = response
        if method == 'tools/list' and 'result' in response:
            retained = {'tool_names': sorted(t['name'] for t in response['result']['tools']),
                        'next_cursor': response['result'].get('nextCursor')}
        self.transcript.append({
            'session': self.number, 'request': request, 'request_sha256': digest(raw),
            'response_sha256': digest(encoded(response)), 'response': retained,
            'elapsed_seconds': time.monotonic() - started,
        })
        return response

    def call(self, name, arguments, expect_error=False):
        response = self.rpc('tools/call', {'name': name, 'arguments': arguments})
        result = response.get('result', {})
        failed = 'error' in response or result.get('isError', False)
        if expect_error:
            if not failed:
                raise AssertionError(f'{name}: expected explicit refusal')
            return response
        if failed:
            raise AssertionError(f'{name}: {response}')
        texts = [c['text'] for c in result['content'] if c.get('type') == 'text']
        if len(texts) != 1:
            raise AssertionError(f'{name}: expected one complete JSON text response')
        self.successful_tools.add(name)
        return json.loads(texts[0])

    def close(self):
        if self.process.poll() is None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                # This PID is exclusively owned by this qualification; no service is touched.
                self.transcript.append({'eof_timeout_cleanup': cleanup_owned(self),
                                        'session': self.number})
                raise RuntimeError('owned stdio runtime did not close normally on EOF')
        self.selector.close()
        self.errors.close()
        if self.process.returncode != 0:
            raise RuntimeError(f'owned stdio runtime exited {self.process.returncode}')
