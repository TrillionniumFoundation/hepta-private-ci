"""Owned Rust stdio transport for one patch OR one restore; no HIA/model calls."""
import os
from pathlib import Path
import select
import signal
import subprocess
import time

from recovery_support import (BINARY, BINARY_SHA, CONFIG, WORKSPACE, TASK, canonical,
    parsed, require, save, process_identity)

CONTROLLED_HISTORICAL_ARTIFACT_ONLY = True


class Stdio:
    def __init__(self, output, journal, allowed_mutation):
        require(allowed_mutation in ('weight_artifact_patch','weight_artifact_restore'), 'DECLARED_MUTATION')
        self.output, self.journal, self.allowed_mutation = Path(output), journal, allowed_mutation
        self.sequence, self.buffer = 0, b''
        self.mutation_state, self.pending_mutation = 'NOT_DISPATCHED', None
        self.tool_call_counts = {'weight_artifact_patch':0,'weight_artifact_restore':0}
        fd = os.open(self.output/'controller.stderr.private',
                     os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.error_stream = os.fdopen(fd,'wb')
        self.proc = subprocess.Popen(
            [str(BINARY),'mcp','--path',str(WORKSPACE),'--runtime-config',str(CONFIG)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.error_stream,
            cwd=str(TASK),start_new_session=True)
        os.set_blocking(self.proc.stdin.fileno(),False)
        os.set_blocking(self.proc.stdout.fileno(),False)
        self.identity = None

    def pin_loaded_binary(self):
        self.identity = process_identity(self.proc.pid)
        require(self.identity['executable_sha256'] == BINARY_SHA and
                self.identity['uid'] == os.geteuid() and
                self.identity['process_group'] == self.proc.pid and
                self.identity['session'] == self.proc.pid, 'OWNED_EXECUTED_BINARY_IDENTITY')
        save(self.output,'NATIVE_OWNER_OPEN.private.json',self.identity)
        self.journal.event('native_owner_pinned',pid=self.proc.pid,
                           executable_sha256=BINARY_SHA,start_ticks=self.identity['start_ticks'])
        return self.identity

    def send(self, message, deadline):
        raw = canonical(message)+b'\n'
        require(len(raw) <= 131072,'RPC_REQUEST_CAP')
        cursor = 0
        while cursor < len(raw):
            left = deadline-time.monotonic()
            require(left > 0 and self.proc.poll() is None,'RPC_SEND_TIMEOUT_OR_CHILD_EXIT')
            _,ready,_ = select.select([],[self.proc.stdin],[],min(1,left))
            if ready:
                try:
                    n = os.write(self.proc.stdin.fileno(),raw[cursor:])
                    require(n > 0,'RPC_ZERO_WRITE')
                    cursor += n
                except BlockingIOError:
                    pass

    def rpc(self, method, params, label, mutation=None):
        require(self.pending_mutation is None,'UNVERIFIED_MUTATION_NO_FURTHER_RPC')
        require(method in ('initialize','tools/list','tools/call'),'BOUNDED_METADATA_OR_MUTATION')
        if method == 'tools/call':
            require(mutation == self.allowed_mutation and params['name'] == mutation and
                    self.mutation_state == 'NOT_DISPATCHED','ONE_DECLARED_MUTATION_ONLY')
        else:
            require(mutation is None,'NO_MUTATION_ON_METADATA_METHOD')
        self.sequence += 1
        call_id = self.sequence
        request = {'jsonrpc':'2.0','id':call_id,'method':method,'params':params}
        save(self.output,label+'.request.private.json',request)
        if mutation:
            self.pending_mutation = {'tool':mutation,'rpc_id':call_id}
            self.mutation_state = 'DISPATCHED_UNVERIFIED'
            self.tool_call_counts[mutation] += 1
            self.journal.event('mutation_dispatch',tool=mutation,rpc_id=call_id,
                               effect_unknown_until_artifact_verification=True)
        deadline = time.monotonic()+30
        self.send(request,deadline)
        frames = 0
        while True:
            while b'\n' in self.buffer:
                line,self.buffer = self.buffer.split(b'\n',1)
                frames += 1
                require(frames <= 1024 and time.monotonic() < deadline,'RPC_FRAME_OR_TIME_LIMIT')
                if not line.strip():
                    continue
                reply = parsed(line)
                require(isinstance(reply,dict),'RPC_OBJECT')
                if reply.get('id') == call_id:
                    require(reply.get('jsonrpc') == '2.0','RPC_VERSION')
                    reference = save(self.output,label+'.response.private.json',reply,cap=4194304)
                    if mutation:
                        self.mutation_state = 'RESPONSE_RECEIVED_UNVERIFIED'
                    self.journal.event('rpc_response_received',rpc_id=call_id,
                                       response=reference,mutation=mutation,
                                       mutation_effect_verified=False if mutation else None)
                    return reply,reference
                require('id' not in reply,'UNEXPECTED_RPC_ID')
            left = deadline-time.monotonic()
            require(left > 0,'RPC_RESPONSE_TIMEOUT')
            ready,_,_ = select.select([self.proc.stdout],[],[],min(1,left))
            if not ready:
                require(self.proc.poll() is None,'RPC_CHILD_EXITED_BEFORE_REPLY')
                continue
            data = os.read(self.proc.stdout.fileno(),65536)
            require(bool(data),'RPC_EOF_BEFORE_REPLY')
            self.buffer += data
            require(len(self.buffer) <= 4194304,'RPC_RESPONSE_CAP')

    def mark_verified(self, artifact_id):
        require(self.mutation_state == 'RESPONSE_RECEIVED_UNVERIFIED' and
                self.pending_mutation is not None,'RECEIPT_AND_FULL_ARTIFACT_REQUIRED')
        self.journal.event('mutation_effect_verified',tool=self.allowed_mutation,
                           artifact_id=artifact_id)
        self.mutation_state,self.pending_mutation = 'ARTIFACT_VERIFIED',None

    def close(self):
        before = self.proc.poll()
        forced = []
        if not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            rc = self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            for sig,label in ((signal.SIGTERM,'SIGTERM_owned_native_group'),
                              (signal.SIGKILL,'SIGKILL_owned_native_group')):
                forced.append(label)
                try:
                    os.killpg(self.proc.pid,sig)
                except ProcessLookupError:
                    pass
                try:
                    rc = self.proc.wait(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    continue
            else:
                raise RuntimeError('OWNED_NATIVE_EXIT_UNVERIFIED')
        self.proc.stdout.close()
        self.error_stream.flush()
        os.fsync(self.error_stream.fileno())
        self.error_stream.close()
        return {'exit_code':rc,'pre_eof_returncode':before,'cleanup_signals':forced,
                'normal_eof':before is None and rc == 0 and not forced,
                'only_owned_native_group_signalled':True}


def tool_value(reply):
    require('error' not in reply,'RPC_ERROR_EFFECT_NOT_PROVEN_ABSENT')
    result = reply.get('result',{})
    require(result.get('isError') is not True,'TOOL_ERROR_EFFECT_NOT_PROVEN_ABSENT')
    texts = [x['text'] for x in result.get('content',[]) if x.get('type') == 'text']
    require(len(texts) == 1,'ONE_NATIVE_JSON_RECEIPT')
    value = parsed(texts[0])
    require(isinstance(value,dict),'NATIVE_RECEIPT_OBJECT')
    return value
