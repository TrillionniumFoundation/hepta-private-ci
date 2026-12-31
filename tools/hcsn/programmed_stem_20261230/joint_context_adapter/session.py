"""Pure standard-library incremental API. Read a forecast before providing a new byte."""
from pathlib import Path
import sys,subprocess,struct,tempfile,os,json

class Session:
    def __init__(self,stage,mode='both'):
        if mode not in ('share10','fusion','both'):raise ValueError('unknown mode')
        self.stage=Path(stage).resolve()
        self.names=('share10','fusion') if mode=='both'else (mode,)
        self._log=tempfile.TemporaryFile(dir=self.stage)
        self.seen=0
        self._done=False
        try:
            self._child=subprocess.Popen([self.stage/'adapter',mode],cwd=self.stage,
                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self._log,bufsize=0)
        except BaseException:
            self._log.close()
            raise
        try:self._receive()
        except BaseException:
            self.close(allow_error=True)
            raise
    def _receive(self):
        goal=len(self.names)*2048
        packet=bytearray()
        while len(packet)<goal:
            block=self._child.stdout.read(goal-len(packet))
            if not block:raise RuntimeError('short probability frame')
            packet.extend(block)
        self.frame=bytes(packet)
        self.probabilities={k:struct.unpack_from('<256d',self.frame,i*2048)for i,k in enumerate(self.names)}
    def observe(self,byte):
        if self._done:raise RuntimeError('ended session')
        if type(byte)is not int or not 0<=byte<256:raise ValueError('require an integer byte')
        if self._child.stdin.write(bytes([byte]))!=1:raise RuntimeError('short write')
        self._receive()
        self.seen+=1
        return self.probabilities
    def cost(self):
        if self._done:return self._final
        fd=self._log.fileno()
        data=os.pread(fd,os.fstat(fd).st_size,0)
        return [json.loads(q)for q in data.splitlines()]
    def close(self,allow_error=False):
        if self._done:return
        try:
            self._child.stdin.close()
            self._child.stdout.close()
            try:status=self._child.wait(timeout=120)
            except subprocess.TimeoutExpired:
                self._child.kill()
                self._child.wait()
                raise
            if status and not allow_error:raise RuntimeError('stream failed')
            self._final=[]if allow_error else self.cost()
        finally:
            self._done=True
            self._log.close()
    def __enter__(self):return self
    def __exit__(self,kind,*rest):self.close(allow_error=kind is not None)
