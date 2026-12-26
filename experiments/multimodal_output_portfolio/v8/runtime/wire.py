"""Text framing and receipt validation, all scheduling decisions run in the Rust process."""
import hashlib
from pathlib import Path
import subprocess
from time import perf_counter_ns


def sha(x):
    return hashlib.sha256(x).hexdigest()


class Controller:
    def __init__(self,binary,folder):
        self.binary=Path(binary).resolve()
        self.folder=Path(folder).resolve()
        self.folder.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.elapsed={k:[] for k in 'BMLD'}
        self.start()

    def start(self):
        self.child=subprocess.Popen([self.binary,self.folder],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def close(self):
        self.child.stdin.close()
        rc=self.child.wait(timeout=15)
        if rc:
            raise RuntimeError('controller failed')

    def raw(self,line):
        self.child.stdin.write(line+'\n')
        self.child.stdin.flush()
        reply=self.child.stdout.readline()
        if not reply:
            raise RuntimeError("no controller result")
        return reply.rstrip('\n')

    def call(self,op,sid,parent,body):
        line=f'{op} {sid} {parent} {body}'
        t=perf_counter_ns()
        reply=self.raw(line)
        self.elapsed[op].append((perf_counter_ns()-t)/1e6)
        if not reply.startswith('OK '):
            raise ValueError(reply)
        _,receipt,action=reply.split(' ',2)
        check=sha(f'hepta-v8-controller-1\n{line}\n{action}'.encode())
        if receipt!=check:
            raise ValueError('receipt link mismatch')
        return receipt,action.split()

    def resume(self,sid,receipt):
        reply=self.raw(f'R {sid} {receipt}')
        if not reply.startswith('OK '+receipt+' '):
            raise ValueError('unknown checkpoint')
        return reply.split()[2:]
