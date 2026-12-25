"""Bounded JSON-lines MCP transport; no reconnect, retry, or child creation."""
import hashlib
import json
import os
import selectors
import signal
import time


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, 'duplicate JSON key')
        out[key] = value
    return out


class Wire:
    """The caller owns exactly one already-started process and its wait4."""
    def __init__(self, process, directory, write_metadata, check_budget):
        self.process = process
        self.directory = directory
        self.write_metadata = write_metadata
        self.check_budget = check_budget
        self.selector = selectors.DefaultSelector()
        self.buffer = bytearray()
        self.messages = []
        self.notifications = 0
        self.frames = 0
        self.requests = 0
        self.notification_sends = 0
        self.sent_bytes = 0
        self.received_ids = set()
        self.poisoned = False
        self.streams = {}
        for name, pipe, cap in [('stdout', process.stdout, 4 << 20),
                                ('stderr', process.stderr, 1 << 20)]:
            os.set_blocking(pipe.fileno(), False)
            handle = (directory / ('mcp.' + name)).open('xb', buffering=0)
            self.streams[name] = {'handle': handle, 'seen': 0, 'stored': 0,
                                  'eof': False, 'cap': cap, 'error': None}
            self.selector.register(pipe, selectors.EVENT_READ, name)
        os.set_blocking(process.stdin.fileno(), False)

    def pump(self, timeout=0.05, parse_frames=True, check_budget=True):
        if check_budget:
            self.check_budget()
        for key, _ in self.selector.select(timeout):
            name = key.data
            try:
                block = os.read(key.fileobj.fileno(), 65536)
            except BlockingIOError:
                continue
            item = self.streams[name]
            if not block:
                self.selector.unregister(key.fileobj)
                item['eof'] = True
                continue
            item['seen'] += len(block)
            keep = block[:max(0, item['cap'] - item['stored'])]
            if keep:
                try:
                    n = item['handle'].write(keep)
                    item['stored'] += n
                    require(n == len(keep), 'partial MCP log write')
                except BaseException as error:
                    self.poisoned = True
                    item['error'] = str(error)
                    raise
            require(item['seen'] <= item['cap'], 'MCP log cap exceeded')
            if name == 'stdout' and parse_frames:
                self.buffer.extend(block)
                while b'\n' in self.buffer:
                    line, _, rest = self.buffer.partition(b'\n')
                    self.buffer[:] = rest
                    require(0 < len(line) <= 1 << 20, 'bounded nonempty JSON-line')
                    self.frames += 1
                    require(self.frames <= 36, 'MCP response frame cap')
                    def invalid(token):
                        raise ValueError('non-finite JSON token: ' + token)
                    value = json.loads(line, object_pairs_hook=unique, parse_constant=invalid)
                    require(type(value) is dict and value.get('jsonrpc') == '2.0', 'JSON-RPC envelope')
                    require('method' not in value or 'id' not in value, 'unexpected server request')
                    if 'id' not in value:
                        require(type(value.get('method')) is str, 'server notification')
                        self.notifications += 1
                        require(self.notifications <= 32, 'notification cap')
                    else:
                        require(type(value['id']) is int and value['id'] not in self.received_ids,
                                'unexpected or duplicate response identity')
                        self.received_ids.add(value['id'])
                        self.messages.append(value)
                require(len(self.buffer) <= 1 << 20, 'unterminated frame cap')

    def send(self, message, ordinal, notification=False):
        require(not self.poisoned, 'transport poisoned')
        raw = (json.dumps(message, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n').encode()
        require(len(raw) <= 1 << 20 and self.sent_bytes + len(raw) <= 1 << 20, 'outbound cap')
        if notification:
            require(self.notification_sends == 0 and 'id' not in message, 'one initialized notification only')
            self.notification_sends += 1
        else:
            require(self.requests < 4 and type(message.get('id')) is int, 'four requests maximum')
            self.requests += 1
        self.write_metadata('WIRE_INTENT_%02d.json' % ordinal,
                            {'message': message, 'bytes': len(raw),
                             'sha256': hashlib.sha256(raw).hexdigest(), 'one_dispatch_only': True})
        offset = 0
        try:
            while offset < len(raw):
                self.check_budget()
                try:
                    n = os.write(self.process.stdin.fileno(), raw[offset:])
                except BlockingIOError:
                    self.pump()
                    continue
                require(n > 0, 'zero stdin write')
                offset += n
                self.sent_bytes += n
            self.write_metadata('WIRE_SENT_%02d.json' % ordinal,
                                {'bytes': offset, 'complete': True, 'requests_issued': self.requests,
                                 'notifications_issued': self.notification_sends})
        except BaseException:
            self.poisoned = True
            raise

    def request(self, identifier, method, params, ordinal):
        self.send({'jsonrpc': '2.0', 'id': identifier, 'method': method, 'params': params}, ordinal)
        while True:
            if self.messages:
                value = self.messages.pop(0)
                self.write_metadata('WIRE_RESPONSE_%02d.json' % ordinal, value, 2 << 20)
                require(value.get('id') == identifier, 'out-of-order response')
                require('error' not in value and type(value.get('result')) is dict, 'RPC returned error')
                return value['result']
            require(not self.streams['stdout']['eof'], 'EOF before response; no retry')
            self.pump()

    def close_stdin(self):
        self.process.stdin.close()

    def drain_killed_original(self):
        # Called only after terminating the original process group. This is a
        # bounded raw-prefix collection, never another send or protocol parse.
        deadline = time.monotonic() + 3
        while self.selector.get_map() and time.monotonic() < deadline:
            try:
                self.pump(0.05, parse_frames=False, check_budget=False)
            except BaseException as error:
                return type(error).__name__ + ': ' + str(error)
        return None if not self.selector.get_map() else 'raw-prefix drain reached three-second cap'

    def finalize(self):
        errors = []
        result = {}
        for name, item in self.streams.items():
            try:
                os.fsync(item['handle'].fileno())
            except BaseException as error:
                item['error'] = item['error'] or str(error)
                errors.append(str(error))
            item['handle'].close()
            result[name] = {k: v for k, v in item.items() if k != 'handle'}
        self.selector.close()
        for pipe in [self.process.stdout, self.process.stderr]:
            pipe.close()
        result.update({'requests_issued': self.requests, 'notifications_issued': self.notification_sends,
                       'sent_bytes': self.sent_bytes, 'response_frames': self.frames,
                       'server_notifications': self.notifications, 'pending_messages': len(self.messages),
                       'pending_stdout_bytes': len(self.buffer), 'poisoned': self.poisoned,
                       'sync_errors': errors})
        return result


def stop_original_group(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    time.sleep(0.1)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
