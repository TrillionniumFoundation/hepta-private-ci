"""Drive our own offline review desk. No outside app or device access."""
from contextlib import closing,contextmanager
from hashlib import sha256
from numbers import Integral
from pathlib import Path
import argparse
import importlib.util
import shutil
import sys
import json
import os
import re
import select
import sqlite3
import subprocess
import tempfile

NAMES = ('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic',
         'RateBook','SearchCreativeWork','SearchScreeningEvent')
SIZES = {'desktop':[884,446],'narrow':[352,640]}
WORKER = Path(__file__).resolve().with_name('qt_intent_worker.py')


def require(test, reason):
    if not test:
        raise RuntimeError(reason)


def normalize(pair):
    if isinstance(pair,(str,bytes,bytearray)):
        raise ValueError('two integer IDs required')
    try:
        i,j=pair
    except (TypeError,ValueError):
        raise ValueError('two integer IDs required') from None
    if any(isinstance(k,bool) or not isinstance(k,Integral) or not 0<=k<=6 for k in (i,j)):
        raise ValueError('intent IDs must be integers in 0..6')
    return (int(i),int(j))


@contextmanager
def reader(root):
    uri=(root/'desk.sqlite').resolve().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(uri,uri=True,timeout=4,isolation_level=None)) as c:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        yield c


def visible(screen):
    hit=re.fullmatch(r'Draft ([1-9][0-9]*)  /  Revision ([0-9]+)  /  (empty|partial|ready|staged|cancelled)',
                     screen['status'])
    require(hit and len(screen['slots'])==2, 'unknown screen')
    obs=[]
    for i,s in enumerate(screen['slots'],1):
        prefix=str(i)+'. '
        require(s.startswith(prefix),'slot label')
        desc=s[len(prefix):]
        obs.append(None if desc=='Empty' else NAMES.index(desc))
    return (int(hit[1]),int(hit[2]),hit[3],*obs)


def observe(root,screen):
    row=visible(screen)
    with reader(root) as c:
        disk=c.execute('SELECT card,rev,state,a,b FROM cards ORDER BY card DESC LIMIT 1').fetchone()
        require(row==disk,'UI disagrees with read-only SQLite observer')
        if row[1]:
            audit=c.execute('SELECT card,rev,state,a,b FROM audit ORDER BY rev DESC LIMIT 1').fetchone()
            require(row==audit,'audit does not corroborate current state')
        else:
            require(row==(1,0,'empty',None,None),'bad genesis')
    return row


class _Desk:
    """Test harness. Root is always a newly created private temporary directory."""
    def __init__(self,root,layout):
        self.root,self.layout=Path(root).resolve(),layout

    def __enter__(self):
        root=str(self.root)
        env=dict(HOME=root,QT_QPA_PLATFORM='offscreen',QT_ACCESSIBILITY='0',
                 XDG_RUNTIME_DIR=root,XDG_CACHE_HOME=root,XDG_CONFIG_HOME=root,
                 XDG_DATA_HOME=root,TMPDIR=root,LC_ALL='C.UTF-8',QT_SCALE_FACTOR='1')
        interpreter=(sys.executable if importlib.util.find_spec('PyQt5') else
                     shutil.which('python3',path=os.defpath))
        require(interpreter, 'PyQt5 interpreter missing')
        self.p=subprocess.Popen([interpreter,'-I','-B',str(WORKER),self.layout],
                cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                env=env,close_fds=True)
        try:
            self.info=self._get()
            require(self.p.pid!=os.getpid() and self.info['renderer']=='offscreen','process isolation')
            self._set(self.info['screen'])
            # Rejected UI commands can leave gaps. A revision is not a token frontier.
            with reader(self.root) as c:
                self.token_counter=c.execute('SELECT COALESCE(MAX(token),0) FROM audit').fetchone()[0]
            self.signals=0
            return self
        except BaseException:
            self.p.kill()
            self.p.communicate()
            raise

    def _get(self):
        require(select.select([self.p.stdout],[],[],35)[0],'Qt worker timeout')
        wire=self.p.stdout.readline(16384)
        if not wire:
            raise RuntimeError('Qt unavailable or failed to initialize, check PyQt5 offscreen support')
        require(wire.endswith(b'\n'),'Qt protocol truncation')
        return json.loads(wire)

    def _set(self,screen):
        controls=screen['controls']
        targets={v[0]:v[1:] for v in controls}
        require(len(controls)==10 and set(targets)==set(NAMES)|{'Stage','Cancel','Reset'}
                and screen['geometry']==SIZES[self.layout],'screen inventory')
        self.row=observe(self.root,screen)
        self.screen,self.targets=screen,targets

    def exchange(self,packet):
        self.p.stdin.write((json.dumps(packet,separators=(',',':'))+'\n').encode('ascii'))
        self.p.stdin.flush()
        reply=self._get()
        self._set(reply['screen'])
        self.signals+=reply['clicked']
        return reply['event']

    def packet(self,name,token=None,rev=None):
        if token is None:
            self.token_counter+=1
            token=self.token_counter
        x,y,_=self.targets[name]
        return dict(op='click',rev=self.row[1] if rev is None else rev,token=token,x=x,y=y)

    def click(self,name):
        old=self.row[1]
        require(self.targets[name][2],'control disabled')
        before=self.signals
        require(self.exchange(self.packet(name))=='changed' and self.row[1]==old+1 and
                self.signals==before+1,'transition refused')
        return self.row

    def stage(self,pair):
        i,j=normalize(pair)
        card,rev,state,a,b=self.row
        require(state=='empty' and a is None and b is None,'draft not empty')
        require(self.click(NAMES[i])==(card,rev+1,'partial',i,None),'first slot')
        require(self.click(NAMES[j])==(card,rev+2,'ready',i,j),'second slot')
        require(self.click('Stage')==(card,rev+3,'staged',i,j),'local staging')
        require(self.exchange({'op':'read'})=='read' and self.row==(card,rev+3,'staged',i,j),
                'terminal readback')
        return dict(card=card,revision=self.row[1],status=self.row[2],observed=list(self.row[3:]),
                    layout=self.layout,external_effect=False,scope='local_draft_only')

    def __exit__(self,kind,*rest):
        p=self.p
        if kind and p.poll() is None:
            p.kill()
        try:
            output,error=p.communicate(timeout=8)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            if not kind:
                raise
            return
        if not kind:
            require(not output and p.returncode==0,'worker shutdown')


def _confirm(root,receipts,expected):
    """After worker exit, independently check every persisted draft and ordered event."""
    with reader(root) as c:
        require(c.execute('PRAGMA quick_check').fetchall()==[('ok',)],'database check')
        rows=c.execute('SELECT card,rev,state,a,b FROM cards ORDER BY card').fetchall()
        history=c.execute('SELECT rev,token,action,card,state,a,b FROM audit ORDER BY rev').fetchall()
    require(len(rows)==len(expected)==len(receipts) and len(history)==4*len(rows)-1,'coverage')
    for k,(row,item,(i,j)) in enumerate(zip(rows,receipts,expected)):
        first=4*k+1
        card=k+1
        segment=history[first-1:first+2]
        if k:
            require(history[first-2]==(first-1,first-1,'Reset',card,'empty',None,None),'reset boundary')
        require(segment==[(first,first,NAMES[i],card,'partial',i,None),
                          (first+1,first+1,NAMES[j],card,'ready',i,j),
                          (first+2,first+2,'Stage',card,'staged',i,j)],'ordered history')
        require(row==(card,first+2,'staged',i,j)==(item['card'],item['revision'],item['status'],
                                                  *item['observed']),'durable draft')
        item['readback_sha256']=sha256(json.dumps([item['layout'],row,segment],
                                      separators=(',',':')).encode('ascii')).hexdigest()
        item['verified']=True


def run_batch(pairs,layout='desktop'):
    """Consume ordered IDs from language_cell.NAMES. Returns local draft receipts only."""
    if layout not in SIZES:
        raise ValueError('layout must be desktop or narrow')
    expected=[normalize(p) for p in pairs]
    if not expected:
        return []
    results=[]
    with tempfile.TemporaryDirectory(prefix='qt-intents-') as tmp:
        root=Path(tmp)
        with _Desk(root,layout) as desk:
            for n,pair in enumerate(expected):
                if n:
                    require(desk.click('Reset')[2:]==('empty',None,None),'reset state')
                results.append(desk.stage(pair))
            require(desk.signals==4*len(results)-1,'click count')
        _confirm(root,results,expected)
    return results


def run_pair(i,j,layout='desktop'):
    return run_batch([(i,j)],layout)[0]


if __name__=='__main__':
    cli=argparse.ArgumentParser(description='Stage drafts only on a private offline Qt desk')
    cli.add_argument('intents',nargs='*',type=int)
    cli.add_argument('--batch',help='JSON array of pairs')
    cli.add_argument('--layout',choices=SIZES,default='desktop')
    args=cli.parse_args()
    if args.batch is None and len(args.intents)==2:
        outcome=run_pair(*args.intents,layout=args.layout)
    elif args.batch is not None and not args.intents:
        outcome=run_batch(json.loads(args.batch),args.layout)
    else:
        cli.error('supply two IDs or --batch')
    print(json.dumps(outcome,indent=2))
