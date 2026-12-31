"""In-memory frames. Every pull checks the same live session under its own lock."""
from pathlib import Path
import sys,threading,wave
sys.path.insert(0,str(Path(__file__).resolve().parent))
from projection import RATE,require

CHUNK=RATE//50


class Frames:
    def __init__(self,source,signature,data):
        self._source=source
        self._signature=signature
        self._data=data
        self._pos=0
        self._closed=False

    def __iter__(self):
        return self

    def __next__(self):
        # The permission point is just before this copy, not when a speaker plays it.
        s=self._source
        with s.lock:
            if self._closed or not current(s,self._signature) or self._pos>=len(self._data):
                self._closed=True
                self._data=b''
                raise StopIteration
            old=self._pos
            self._pos+=2*CHUNK
            return self._data[old:self._pos]


def current(s,key):
    ver,ticket,state,digit=key
    return (type(s.rev) is int and s.rev==ver and s.ticket is ticket
            and s.state==state and s.digit==digit and type(s.digit)==type(digit))


def announcement(s,ticket,version,voice):
    """For an existing joint_confirm_voice.Session. Carries no authority to confirm."""
    with s.lock:
        require(type(version) is int and version>=1 and s.rev==version and type(s.rev) is int)
        state=s.state
        require(type(state) is str and state in ('hypothesis','unknown','withdrawn'))
        require(s.ticket is ticket and (ticket is None)==(state=='withdrawn'))
        require(type(s.digit) is int)
        if state=='hypothesis':
            require(0<=s.digit<=9)
            digits=str(s.digit)
        else:
            require(s.digit==-1)
            digits=''
        key=(version,ticket,state,s.digit)
    # Do not hold the receiver lock during synthesis. Check again before opening.
    pcm=voice.render(voice.bank.indices(state,digits))
    with s.lock:
        require(current(s,key))
        return Frames(s,key,pcm.tobytes())


def save(path,frames):
    """Export the accepted prefix. This does not retract samples already returned."""
    with Path(path).open('xb') as fp:
        with wave.open(fp,'wb') as f:
            f.setparams((1,2,RATE,0,'NONE','not compressed'))
            for chunk in frames:f.writeframesraw(chunk)
