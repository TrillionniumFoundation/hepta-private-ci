# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Pinned derivative of the actual V75 stdio client; no implicit dispatch."""


from pathlib import Path

import fcntl

import hashlib

import json

import os

import queue

import re

import stat

import struct

import subprocess

import sys

import threading

import time

MAX_LINE = 2 * 1024 * 1024
MAX_STDOUT = 16 * 1024 * 1024

def need(condition, code):
    if not condition:
        raise ValueError(code)

def sha(body):
    return hashlib.sha256(body).hexdigest()

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False) + '\n').encode()

def strict_loads(body):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'DUPLICATE_JSON_KEY')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('NONFINITE_JSON')
    return json.loads(body, object_pairs_hook=unique, parse_constant=invalid)

def no_symlink_components(path):
    need(path.is_absolute() and '..' not in path.parts, 'ABSOLUTE_UNAMBIGUOUS_PATH')
    for item in (path, *path.parents):
        need(not item.is_symlink(), 'NO_SYMLINK_COMPONENT')

def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns,
            st.st_ctime_ns, st.st_mode, st.st_nlink, st.st_uid)

def regular(path, cap, expected=None):
    path = Path(path)
    no_symlink_components(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, 'BOUNDED_REGULAR_FILE')
        body = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(body) == before.st_size and identity(before) == identity(after)
         == identity(path.lstat()), 'STABLE_COMPLETE_FILE')
    if expected is not None:
        need(len(body) == expected['bytes'] and sha(body) == expected['sha256'],
             'PINNED_FILE_IDENTITY')
    return body

def exclusive(path, body):
    no_symlink_components(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(body)
        while view:
            count = os.write(fd, view)
            need(count > 0, 'COMPLETE_EXCLUSIVE_WRITE')
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    need(regular(path, len(body)) == body, 'EXCLUSIVE_WRITE_READBACK')

def append_complete(stream, body):
    view = memoryview(body)
    while view:
        count = stream.write(view)
        need(count is not None and count > 0, 'COMPLETE_APPEND')
        view = view[count:]
    os.fsync(stream.fileno())

def safetensors_header(body):
    need(len(body) >= 8, 'SAFETENSORS_PREFIX')
    length = struct.unpack('<Q', body[:8])[0]
    need(0 < length <= 1048576 and 8 + length <= len(body), 'SAFETENSORS_HEADER_BOUND')
    return strict_loads(body[8:8+length]), 8 + length

class MCP:
    """Derivative of the retained, successful roundtrip's stdio client.

    Requests have no automatic retry. Unknown replies never trigger an inverse.
    Cleanup closes stdin normally and never sends SIGTERM or SIGKILL.
    """
    def __init__(self, executable_fd, root, config):
        self.root = Path(root)
        self.config = Path(config)
        self.sequence = 0
        self.responses = queue.Queue()
        self.transcript = (self.root / 'MCP_TRANSCRIPT.jsonl').open('xb', buffering=0)
        self.stdout_file = (self.root / 'MCP_STDOUT.jsonl').open('xb', buffering=0)
        self.stderr_file = (self.root / 'MCP_STDERR.log').open('xb', buffering=0)
        self.child = subprocess.Popen(
            ['/proc/self/fd/' + str(executable_fd), 'mcp', '--path', str(self.root),
             '--runtime-config', str(self.config)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=self.stderr_file,
            pass_fds=(executable_fd,), cwd=self.root)
        self.raw_bytes = 0
        def reader():
            try:
                while True:
                    line = self.child.stdout.readline(MAX_LINE + 1)
                    if not line:
                        self.responses.put(None)
                        return
                    self.raw_bytes += len(line)
                    need(len(line) <= MAX_LINE and line.endswith(b'\n')
                         and self.raw_bytes <= MAX_STDOUT, 'BOUNDED_MCP_STDOUT')
                    append_complete(self.stdout_file, line)
                    self.responses.put(line)
            except BaseException as exc:
                self.responses.put(exc)
        self.reader = threading.Thread(target=reader, daemon=True)
        self.reader.start()

    def send(self, value):
        body = encoded(value)
        need(len(body) <= MAX_LINE, 'BOUNDED_MCP_REQUEST')
        append_complete(self.transcript, encoded({'direction':'request', 'message':value}))
        self.child.stdin.write(body)
        self.child.stdin.flush()

    def request(self, method, params, deadline_seconds=30):
        self.sequence += 1
        ident = self.sequence
        self.send({'jsonrpc':'2.0', 'id':ident, 'method':method, 'params':params})
        deadline = time.monotonic() + deadline_seconds
        for _ in range(64):
            remaining = deadline - time.monotonic()
            need(remaining > 0, 'MCP_REPLY_DEADLINE')
            line = self.responses.get(timeout=remaining)
            need(line is not None, 'MCP_CLOSED_BEFORE_REPLY')
            if isinstance(line, BaseException):
                raise line
            response = strict_loads(line)
            append_complete(self.transcript, encoded({'direction':'response', 'message':response}))
            if response.get('id') != ident:
                continue
            need('error' not in response and 'result' in response, 'MCP_PROTOCOL_REJECTION')
            return response['result']
        raise ValueError('MCP_NOTIFICATION_BOUND')

    def call(self, name, args, seconds):
        result = self.request('tools/call', {'name':name, 'arguments':args}, seconds)
        need(result.get('isError') is not True, 'MCP_TOOL_REJECTION_' + name)
        texts = [item['text'] for item in result.get('content', []) if item.get('type') == 'text']
        need(len(texts) == 1, 'MCP_SINGLE_TEXT_RESULT')
        return strict_loads(texts[0])

    def close(self):
        result = {'pid':self.child.pid, 'forced_signal_sent':False,
                  'exit_code':None, 'exit_observed':False}
        try:
            self.child.stdin.close()
            try:
                result['exit_code'] = self.child.wait(timeout=20)
                result['exit_observed'] = True
            except subprocess.TimeoutExpired:
                result['exit_wait_expired'] = True
            self.reader.join(timeout=2)
            result['stdout_reader_joined'] = not self.reader.is_alive()
        except BaseException as exc:
            result['close_error_type'] = type(exc).__name__
        self.transcript.close()
        if not self.reader.is_alive():
            self.stdout_file.close()
        self.stderr_file.close()
        return result
