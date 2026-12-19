"""Voluntary host-side MCP instrumentation. No discovery or interception of other clients."""
if not __debug__:raise RuntimeError('assertions required')
from pathlib import Path
from contextlib import closing
import json, sqlite3, sys, re, threading, subprocess, os

HERE=Path(__file__).resolve().parent
ENTRY=HERE.parents[1]/'decentralized-cell-learning-r15-20261213/bridge/sidecar.py'

class Sidecar:
    """One trusted supervisor owns this process and supplies verified permissions."""
    def __init__(self,root,create=False):
        self.root=Path(root)
        self.schema=json.loads((self.root/'schema.json').read_bytes())
        marker=self.root/'host-protocol'
        if create:
            if {p.name for p in self.root.iterdir()}!={'schema.json'}:
                raise ValueError('separate new state directory required')
            with marker.open('x') as f:f.write('mcp-success-only-v1')
        if marker.read_text()!='mcp-success-only-v1':
            raise ValueError('dedicated host directory required')
        self.proc=subprocess.Popen([sys.executable,'-B',str(ENTRY),str(self.root)]+(['--create'] if create else []),
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
        self.lock=threading.Lock()
        self.live=set()
        self.unsettled=set()
        if not create:
            for source in range(4):
                uri=(self.root/f'home{source}.db').resolve().as_uri()+'?mode=ro'
                with closing(sqlite3.connect(uri,uri=True)) as db:
                    for u,g in db.execute('SELECT DISTINCT u,g FROM events WHERE episode IS NOT NULL AND success IS NULL'):
                        self.unsettled.add((source,u,g))

    def close(self):
        with self.lock:
            self.live.clear()
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc.wait(timeout=30)

    def request(self,subject,op,**kw):
        # Internal only. No generic endpoint is exported to agents.
        s,u,g=subject
        if any(type(x)!=int or not 0<=x<2**31 for x in subject) or s>3:raise ValueError('identity')
        row=dict(source=s,user=u,generation=g,op=op,**kw)
        self.proc.stdin.write(json.dumps(row,separators=(',',':'))+'\n')
        self.proc.stdin.flush()
        ans=json.loads(self.proc.stdout.readline())
        if not ans['ok']:return None
        return ans['result']

    def permit(self,subject,*,user,provider):
        """Host calls only after checking the current grant pair outside the model."""
        if user is not True or provider is not True:raise PermissionError('both approvals required')
        with self.lock:
            for role in ('user','provider'):
                if self.request(subject,'grant',role=role) is not True:
                    raise PermissionError('local authorization rejected')
            self.live.add(subject)

    def retire(self,subject,role):
        if role not in ('user','provider'):raise ValueError('unknown role')
        with self.lock:
            self.live.discard(subject)
            result=self.request(subject,'retire',role=role)
            if not result or result[-1] is not True:raise RuntimeError('retirement unconfirmed')
            self.unsettled.discard(subject)
            return result

    def allowed(self,subject):
        with self.lock:return subject in self.live

    def submit(self,subject,op,**kw):
        with self.lock:
            if subject not in self.live or self.unsettled:return None
            return self.request(subject,op,**kw)

    def _rows(self,subject):
        source,user,generation=subject
        uri=(self.root/f'home{source}.db').resolve().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(uri,uri=True)) as db:
            return list(db.execute('select e,episode,success,turns from events where u=? and g=? order by e',
                                   (user,generation)))

    def publish(self,subject,events):
        # This supervisor is the sole writer. Reserve a 64-ID range even for
        # short episodes. A longer replay must not append a second suffix.
        with self.lock:
            if subject not in self.live:return 'dropped'
            if subject in self.unsettled:return 'recover_first'
            anchor=events[0]['id']
            prior=[e for e,*_ in self._rows(subject) if e//64==anchor//64]
            if prior and prior!=[r['id'] for r in events]:return 'conflict'
            self.unsettled.add(subject)
            n=self.request(subject,'observe',events=events)
            if n is None:return 'not_committed'
            outcome=[dict(anchor=anchor,success=1,turns=len(events))]
            m=self.request(subject,'terminal',outcomes=outcome)
            if m is None:return 'terminal_unconfirmed'
            self.unsettled.discard(subject)
            return 'published' if n else 'replayed'

    def recover(self,subject):
        # Only this protocol ever writes events here. Each durable observe
        # follows a positive independent host verdict and covers the whole batch.
        with self.lock:
            if subject not in self.live:raise PermissionError('renew local approvals first')
            batches={}
            for e,episode,y,n in self._rows(subject):
                batches.setdefault(e//64,[]).append((e,episode,y,n))
            todo=[]
            for ep,rows in batches.items():
                if any(r[0]!=64*ep+i or r[1]!=(ep if i==0 else None) or
                       (i and r[2:]!=(None,None)) for i,r in enumerate(rows)):
                    raise ValueError('unexpected episode layout')
                if rows[0][2:]==(None,None):
                    todo.append(dict(anchor=64*ep,success=1,turns=len(rows)))
                elif rows[0][2:]!=(1,len(rows)):raise ValueError('unexpected outcome')
            for i in range(0,len(todo),1024):
                chunk=todo[i:i+1024]
                if self.request(subject,'terminal',outcomes=chunk)!=len(chunk):
                    raise RuntimeError('unconfirmed recovery')
            self.unsettled.discard(subject)
            return len(todo)

    def predict(self,subject,reader,request,flags):
        return self.submit(subject,'predict',reader=reader,request=request,flags=flags)

class Attempt:
    """Serial actions within one episode, separate Attempt per concurrent agent.
    Use a host-assigned nonrepeating episode number for this subject and generation.
    All model-facing callbacks stay outside the authority holder.
    """
    def __init__(self,client,sidecar,subject,episode,approved):
        if type(episode)!=int or not 0<=episode<2**25:raise ValueError('episode')
        self.client=client
        self.sink=sidecar
        self.subject=subject
        self.episode=episode
        self.approved=frozenset(approved)
        if not self.approved.issubset(sidecar.schema['actions'][1:]):raise ValueError('vocabulary')
        self.pending=[]
        self.busy=False
        self.eligible=sidecar.allowed(subject)
        self.done=False

    def discard(self):
        self.eligible=False
        self.pending.clear()

    async def call_tool(self,name,arguments=None,*,flags=None,**kw):
        """Forward exactly once. A dropped action disqualifies this entire episode."""
        if self.busy or self.done:self.discard()
        self.busy=True
        try:
            if (not self.eligible or not self.sink.allowed(self.subject) or name not in self.approved
                or type(flags)!=str or not re.fullmatch('[01]{61}',flags) or len(self.pending)>=64):
                self.discard()
            result=await self.client.call_tool(name,arguments,**kw)
            if self.eligible and self.sink.allowed(self.subject) and result.isError is False:
                self.pending.append((flags,name))
            else:self.discard()
            return result
        except BaseException:
            self.discard()
            raise
        finally:self.busy=False

    def finish(self,success):
        """Host supplies independent terminal. Only publish complete successful traces."""
        if self.done or self.busy or success is not True or not self.pending or not self.eligible:
            self.discard()
            self.done=True
            return 'dropped'
        self.done=True
        anchor=self.episode*64
        events=[dict(id=anchor+i,episode=self.episode if i==0 else None,flags=f,action=a)
                for i,(f,a) in enumerate(self.pending)]
        self.discard()
        # Observe and terminal are two idempotent sidecar commits, not one.
        # Uncertain failures must never be resolved by reissuing the tool.
        try:
            return self.sink.publish(self.subject,events)
        except (OSError,ValueError,sqlite3.Error):
            return 'uncertain'
