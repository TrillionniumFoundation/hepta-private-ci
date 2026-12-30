"""Trusted local message delivery and two-store agreement. No third durable head."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from threading import Lock
from chain import HERE,Refusal,compare,pack,require,tip


class Process:
    def __init__(self,folder):
        self.folder = folder
        self.role = folder.name
        self.lock = Lock()
        self.proc = None
        self.started = 0
        self.stops = []
        self.start()

    def start(self):
        require(self.proc is None,'running')
        path = str(self.folder)
        self.proc = subprocess.Popen([sys.executable,'-B',str(HERE/'service.py'),self.role],
            cwd=self.folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            text=True,env=dict(os.environ,TMPDIR=path,TMP=path,TEMP=path,
                               PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'))
        self.started += 1
        require(self.read()==dict(ready=self.role),'bootstrap')

    def read(self):
        p = self.proc
        require(select.select([p.stdout],[],[],45)[0],'timeout')
        line = p.stdout.readline()
        if not line:
            code = p.wait(timeout=10)
            err = p.stderr.read()
            self.release()
            if code not in (71,72,81,82):
                raise RuntimeError((code,err[-1500:]))
            self.stops.append(code)
            raise Refusal('cut_'+str(code))
        response = json.loads(line)
        if 'error' in response:
            raise Refusal(response['error'])
        return response

    def call(self,**q):
        with self.lock:
            require(self.proc is not None,'offline_'+self.role)
            self.proc.stdin.write(json.dumps(q)+'\n')
            self.proc.stdin.flush()
            return self.read()

    def release(self):
        for f in (self.proc.stdin,self.proc.stdout,self.proc.stderr):
            f.close()
        self.proc = None

    def stop(self):
        if self.proc is not None:
            self.proc.stdin.close()
            status = self.proc.wait(timeout=15)
            self.release()
            require(status==0,'bad_shutdown')


class Relay:
    """Agreement required on every ordinary call. Repairs run separately, without writers."""
    def __init__(self,a,b,request):
        self.a,self.b,self.request = a,b,request

    def local(self,op,**q):
        return self.a.call(op=op,**self.request,**q)

    def enroll(self):
        initial = self.local('enroll')['chain']
        require(len(initial)==1,'genesis')
        self.b.call(op='enroll',record=initial[0])
        return self.status()

    def snapshots(self):
        first = self.b.call(op='read')['chain']
        a = self.local('read')
        last = self.b.call(op='read')['chain']
        require(pack(first)==pack(last),'moving_witness')
        return a,last,compare(a['chain'],last)

    def status(self):
        a,b,diff = self.snapshots()
        require(diff==0,'disagreement')
        newest = b[-1]
        result = dict(ticket=tip(b),tick=newest['head']['tick'],revoked=newest['revoked'])
        if not newest['revoked'] and 'ids' in a:
            result.update(ids=a['ids'])
        return result

    def change(self,expected,op='advance',*,stop=None,cut='',**extra):
        require(op in ('revoke','advance'),'operation')
        current = self.status()
        require(pack(expected)==pack(current['ticket']),'stale_public')
        require(not current['revoked'],'revoked')
        proposal = self.local(op,expected=expected,stop=stop,cut=cut,**extra)
        response = self.b.call(op='append',expected=expected,record=proposal['record'],cut=cut)
        new = self.status()
        require(pack(new['ticket'])==pack(response['tip']),'later_commit')
        return new

    def recover(self,*,cut=''):
        # Explicit maintenance with ordinary requests quiesced. Never truncate either log.
        a,b,diff = self.snapshots()
        a = a['chain']
        copied = 0
        calls = [0,0]
        if diff>0:
            for item in a[len(b):]:
                self.b.call(op='append',expected=tip(b),record=item,cut=cut)
                b.append(item)
                copied += 1
        if diff<0:
            for item in b[len(a):]:
                out = self.local('replay',expected=tip(a),record=item,cut=cut)
                require(pack(out['record'])==pack(item),'rebuild')
                a.append(item)
                calls = [x+y for x,y in zip(calls,out['calls'])]
                copied += 1
        status = self.status()
        return dict(recovered=copied,receiver='B' if diff>0 else ('A' if diff<0 else None),
                    calls=calls,status=status)
