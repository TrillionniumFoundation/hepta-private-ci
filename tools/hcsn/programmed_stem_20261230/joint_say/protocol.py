"""Synthetic transport and interruption tests. The public adapter consumes the existing Session."""
from hashlib import sha256
from pathlib import Path
import tempfile,threading,io,sys,wave
import numpy as np
from measure import TEST,DIGITS,phrase
from projection import Bank,require
from delivery import announcement,Frames,save,CHUNK


class TestSource:
    """Only for exercising 1 to 4 digits, since Session exposes just one."""
    def __init__(self,digits):
        self.rev=1
        self.ticket=object()
        self.lock=threading.Lock()
        self.digit=digits
        self.state='hypothesis'

    def open(self,raw):
        key=(self.rev,self.ticket,self.state,self.digit)
        require(self.digit.isdecimal() and self.ticket is not None)
        return Frames(self,key,raw)

    def revoke(self):
        with self.lock:
            self.ticket=None
            self.state='withdrawn'
            self.digit=-1


def unable(op):
    try:op()
    except ValueError:return 1
    raise AssertionError('unexpected acceptance')


def cross(voice):
    void=voice.render(voice.bank.indices('withdrawn'))
    # These diagnostics independently report what the old prefix may still convey.
    for digits in list('0123456789')+[d for d in TEST if len(d)==4]:
        pcm=voice.render(voice.bank.indices('hypothesis',digits))
        total=len(pcm)//CHUNK
        for a in [1,2,3]:
            stop=(total*a//4)*CHUNK
            yield digits,stop,np.concatenate((pcm[:stop],void))


def exhaust(voice):
    raw_void=voice.render(voice.bank.indices('withdrawn')).tobytes()
    total=0
    lines=[]
    for digits in list('0123456789')+TEST:
        raw=voice.render(voice.bank.indices('hypothesis',digits)).tobytes()
        cells=len(raw)//(2*CHUNK)
        for i in range(cells+1):
            seq=TestSource(digits)
            old=seq.open(raw)
            require(b''.join(next(old) for _ in range(i))==raw[:2*CHUNK*i])
            seq.revoke()
            require(not list(old))
            void=Frames(seq,(1,None,'withdrawn',-1),raw_void)
            require(b''.join(void)==raw_void)
            total+=1
        lines.append([digits,cells+1])
    return dict(cuts=total,per_code=lines,void=sha256(raw_void).hexdigest())


def sessions(voice,work):
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'joint_confirm_voice'))
    from combine import Session
    # Transport is tested with explicit digit fixtures. No pen or recording is implied.
    class Fixture:
        def read(self,pen,sound):
            return pen if pen==sound else -1
    s=Session(Fixture())
    denied=0
    cases=0
    for digit in range(10):
        raw=voice.render(voice.bank.indices('hypothesis',str(digit))).tobytes()
        t=s.begin()
        denied+=unable(lambda:announcement(s,t,s.rev,voice))
        result=s.offer((t,digit),(t,digit))
        require(result['status']=='hypothesis' and result['authority']=='DENY_ALL')
        ver=result['version']
        denied+=unable(lambda:announcement(s,t,ver-1,voice))
        denied+=unable(lambda:announcement(s,object(),ver,voice))
        require(b''.join(announcement(s,t,ver,voice))==raw)
        f=announcement(s,t,ver,voice)
        require(next(f)==raw[:2*CHUNK])
        require(s.withdraw(t)['status']=='withdrawn')
        require(not list(f))
        denied+=unable(lambda:announcement(s,t,ver,voice))
        v=announcement(s,None,ver,voice)
        require(b''.join(v)==voice.render(voice.bank.indices('withdrawn')).tobytes())
        v=announcement(s,None,ver,voice)
        u=s.begin()
        require(not list(v) and s.rev==ver+1)
        require(s.offer((u,digit),(u,digit))['status']=='hypothesis')
        p=announcement(s,u,s.rev,voice)
        s.confirm(u,digit)
        require(not list(p))
        denied+=unable(lambda:announcement(s,u,s.rev,voice))
        u=s.begin()
        require(s.offer((u,digit),(u,-1))['status']=='unknown')
        require(b''.join(announcement(s,u,s.rev,voice))==voice.render(voice.bank.indices('unknown')).tobytes())
        u=s.begin()
        s.offer((u,digit),(u,digit))
        p=announcement(s,u,s.rev,voice)
        u=s.begin()
        s.offer((u,digit),(u,digit))
        require(not list(p))
        cases+=1
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        path=Path(tmp)/'candidate.wav'
        save(path,announcement(s,u,s.rev,voice))
        with wave.open(str(path),'rb') as f:
            require(f.getnchannels()==1 and f.getframerate()==16000 and f.getsampwidth()==2)
            require(f.readframes(f.getnframes())==raw)
    # An explicit state change during rendering must not hand out a stale frame handle.
    class Interrupt:
        bank=voice.bank
        def render(self,ids):
            s.withdraw(u)
            return voice.render(ids)
    denied+=unable(lambda:announcement(s,u,s.rev,Interrupt()))
    return dict(states=cases,invalid_open=denied,saved_wav_verified=True,blocked_inflight=True)


def reject(page,voice,scratch):
    failed=0
    for status,d in [('hypothesis',''),('noted','3'),('hypothesis','99999'),
                     ('withdrawn','5'),('unknown','0'),('hypothesis',True),('hypothesis','２'),
                     ('waiting',''),('hypothesis',None),('hypothesis','4.2'),('hypothesis','-4')]:
        failed+=unable(lambda:voice.bank.indices(status,d))
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        path=Path(tmp)/'corrupt.u8'
        data=bytearray(Path(page).read_bytes())
        for i in [0,25248,32735,71679]:
            data[i]^=1
            path.write_bytes(data)
            failed+=unable(lambda:Bank(path))
            data[i]^=1
    for i in [25247,25249]:failed+=unable(lambda:Bank(page,i))
    return failed
