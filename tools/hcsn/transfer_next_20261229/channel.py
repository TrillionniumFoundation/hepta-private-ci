"""Sequential one-bit channel. Only the judge process parses the data."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import numpy as np
from judge import issue,receive,stop,must


class Channel:
    def __init__(self,path,phase,name,first):
        cmd = [sys.executable,"-BS",str(Path(__file__).with_name("judge.py")),
               str(path),phase,name,str(first)]
        self.proc = subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                     text=True,bufsize=1)
        n,self.group,start = self.proc.stdout.readline().split()
        self.n = int(n)
        self.phase = phase
        self.chain = sha256(b"digits/1"+phase.encode()+name.encode()+
                            bytes([first+1])+bytes.fromhex(self.group)).digest()
        must(self.chain.hex()==start and 0<self.n<=1797,"assignment")
        self.keys = set()
        self.last = b""
        self.token = None

    def read(self):
        must(self.token is None,"previous task")
        pixels = bytes.fromhex(self.proc.stdout.readline())
        self.token = sha256(b"digit-try-v1\0"+pixels).digest()
        must(len(pixels)==64 and max(pixels)<=16 and self.last<self.token
             and (self.token[0]<128)==(self.phase=="adapt"),"input group")
        self.last=self.token
        self.keys.add(self.token)
        return np.frombuffer(pixels,dtype=np.uint8).reshape(8,8)

    def submit(self,stage,p):
        self.chain = issue(self.chain,self.token,stage,p)
        print(stage,p,self.chain.hex(),file=self.proc.stdin,flush=True)
        bit = self.proc.stdout.readline().strip()
        must(bit in ("0","1"),"feedback")
        self.chain = receive(self.chain,int(bit))
        return int(bit)

    def end(self):
        print("stop",file=self.proc.stdin,flush=True)
        self.chain = stop(self.chain,self.token)
        self.token = None

    def __enter__(self):
        return self

    def __exit__(self,kind,value,trace):
        if kind is not None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
            return False
        must(self.token is None and len(self.keys)==self.n and
             sha256(b"".join(sorted(self.keys))).hexdigest()==self.group,"coverage")
        self.proc.stdin.close()
        expected = self.proc.stdout.readline().strip()
        must(not self.proc.stdout.read(1) and self.proc.wait(timeout=15)==0
             and expected==self.chain.hex(),"verdict chain")
        self.proc.stdout.close()
