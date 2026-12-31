"""A local file-backed supervisor. It does not amend any native Hepta trust or activation API."""
import json,os,fcntl,sys,tempfile
from contextlib import contextmanager
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from material import ROUTES,sha,blob
from consume import latest,open_cold,require,STEPS

# These three grant strings are explicit experiment inputs. They are not credentials.
READ='local-read'
ATTACH='local-attach'
UNDO='local-withdraw'
INIT='initialize-owned-test'
SCOPES=(*ROUTES,'old')
ZERO='0'*64
APPROVED='ec4c6a678d7c521d965b45e782dce4024eeb1b774edfa8d243b20e7d096199c6'


def durable(folder):
    fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def publish(path,raw):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)
    durable(path.parent)


def mandatory(path):
    raw=path.read_bytes()
    obj=json.loads(raw)
    require(blob(obj)==raw,'not canonical')
    return obj


def verb(n):
    if type(n)!=int or not 1<=n<=len(STEPS):
        raise ValueError('step out of range')
    return UNDO if n in (9,10,12) else ATTACH


def dispatch(n):
    if n==0:return {}
    verb(n)
    result={scope:1 for scope in SCOPES}
    if n in (8,11):
        result.update({s:n for s in ROUTES})
    elif n in (10,12):
        result.update({s:n for s in ROUTES})
    else:
        result.update({s:k for k,s in enumerate(ROUTES,2) if k<=n})
    # old always reads the original owner. Even a pooled approval cannot silently retarget it.
    return result


class Owner:
    def __init__(self,path):
        self.lab=path
        self.ledger=path/'ledger'
        self.fence=path/'witness'
        self.lock=self.fence/'lock'
        self.binary=path/'site/compiled/target/debug/neuron-consumer'

    @contextmanager
    def mutex(self):
        with self.lock.open('rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            try:yield
            finally:fcntl.flock(lock,fcntl.LOCK_UN)

    def contents(self):
        self.catalog=mandatory(self.lab/'catalog.json')
        self.release=json.loads((self.lab/'tables/release.json').read_bytes())
        require(sha(blob(self.release))==self.catalog['release']==APPROVED,'independent review missing')
        require(self.release['protected_old']==self.release['sources']['root']['gate']['locked'],'old missing')
        old=self.release['sources']['merged']['gate']['validation']
        require(old['brier']<=.0001 and old['nll']<=.001,'retention')
        require(sha(self.binary.read_bytes())==self.catalog['binary'],'runtime')
        return sha(blob(self.catalog))

    def bootstrap(self,approved=None):
        require(approved==INIT and not self.fence.exists() and not self.ledger.exists(),'no initialization')
        key=self.contents()
        self.ledger.mkdir()
        self.fence.mkdir()
        self.lock.touch(exist_ok=False)
        first=blob(dict(epoch=0,tip=ZERO,catalog=key))
        publish(self.ledger/'ack',first)
        publish(self.fence/'head',first)
        durable(self.lab)
        return 0

    def event(self,n,prev):
        role=STEPS[n-1]
        targets=list(range(2,8)) if n==9 else [n]
        records={str(j):sha(blob(self.catalog['records'][str(j)])) for j in targets}
        return dict(epoch=n,kind=verb(n),role=role,parent=prev['tip'],catalog=prev['catalog'],
                    routes=dispatch(n),consumers=records,protected=self.release['protected_old'])

    def location(self,n):
        return self.ledger/f'{n}.json'

    def active(self):
        tip=mandatory(self.fence/'head')
        ack=mandatory(self.ledger/'ack')
        key=self.contents()
        require(type(tip['epoch']) is int and 0<=tip['epoch']<=len(STEPS),'bad epoch')
        require(tip['catalog']==key and ack['catalog']==key,'bad binding')
        # Only a one-step unacknowledged fence may be completed. No on-demand initialization.
        require(ack['epoch'] in (tip['epoch']-1,tip['epoch']) and ack['epoch']>=0,'ack order')
        state=dict(epoch=0,tip=ZERO,catalog=key)
        for n in range(1,tip['epoch']+1):
            if state['epoch']==ack['epoch']:require(ack==state,'stale ack')
            expected=blob(self.event(n,state))
            require(self.location(n).read_bytes()==expected,'event not retained')
            state=dict(epoch=n,tip=sha(expected),catalog=key)
        require(state==tip,'fork')
        if ack['epoch']==tip['epoch']:require(ack==tip,'ack mismatch')
        else:publish(self.ledger/'ack',blob(tip))
        return tip

    def open(self,n):
        return open_cold(self.lab,self.binary,self.catalog,n,self.release)

    def advance(self,expected,role=None,grant=None,stop=None):
        with self.mutex():
            now=self.active()
            require(type(expected) is int and expected==now['epoch'],'stale')
            n=expected+1
            require(verb(n)==grant and STEPS[n-1]==role,'not approved')
            event=self.event(n,now)
            for version in event['consumers']:self.open(int(version))
            # Check the retained owner even if no request in this epoch addressed it.
            if n!=1:self.open(1)
            data=blob(event)
            if self.location(n).exists():
                require(self.location(n).read_bytes()==data,'different prepared event')
            else:
                publish(self.location(n),data)
            if stop=='prepared':os._exit(71)
            next_head=blob(dict(epoch=n,tip=sha(data),catalog=now['catalog']))
            publish(self.fence/'head',next_head)
            if stop=='committed':os._exit(72)
            publish(self.ledger/'ack',next_head)
            return n

    def query(self,expected,source=None,scope=None,grant=None,extend=False):
        with self.mutex():
            now=self.active()
            require(type(expected) is int and expected==now['epoch'] and expected>0,'stale')
            require(grant==READ and source==scope and scope in SCOPES,'no read')
            version=dispatch(expected)[scope]
            proof=self.open(version)
            end=latest(self.lab,self.binary,self.catalog,version,self.release,scope) if extend else None
            return dict(epoch=expected,owner=version,table=proof['table'],scope=scope,end=end,
                        prior=proof['actions'],authority=False)


def main():
    if not __debug__ or len(sys.argv)!=2:raise SystemExit(2)
    stage=Path(sys.argv[1]).resolve()
    require(stage.parent==Path(__file__).resolve().parent,'outside this lab')
    owner=Owner(stage)
    message=json.load(sys.stdin)
    operations={'init':owner.bootstrap,'advance':owner.advance,'query':owner.query}
    try:
        answer=operations[message.pop('op')](**message)
        print(json.dumps({'ok':True,'reply':answer}))
    except (OSError,ValueError,KeyError,RuntimeError,TypeError) as exc:
        print(json.dumps({'ok':False,'reason':type(exc).__name__}))


if __name__=='__main__':main()
