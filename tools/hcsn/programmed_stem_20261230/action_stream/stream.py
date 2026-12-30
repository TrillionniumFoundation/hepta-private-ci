"""Prefix classifier and optional exact final evidence replay with no accumulated input."""
import base64
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import unicodedata
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from action_stream.rules import (f,INDEX,NEG,CANDIDATES,COLUMNS,compile_rules,projected,
                                 TABLES,select_programs)
from intent_fast.fast import ExactStream

VERSION="hepta.intent.action.stream.v1"
SCRIPT,FEATURES,LEGACY,WEIGHTS=f.assets()
NUMBER_WORDS=set("one two three four five six seven eight nine ten eleven twelve".split())
HOURS=set("一二三四五六七八九十零两")
VOCAB=set().union(*FEATURES.keys(),*LEGACY.keys(),NUMBER_WORDS,HOURS,{"点","时","at"})
TOKEN=re.compile(r"[a-z]+|[0-9]+|[\u3400-\u9fff]")
LENGTH=max(map(len,VOCAB))
WINDOW=max(map(len,(*FEATURES,*LEGACY)))
OTHER="q"*(LENGTH+1)
DIGIT="9"*(LENGTH+1)
ID=sha256((VERSION+sha256(Path(__file__).read_bytes()).hexdigest()+
           sha256((HERE/"rules.py").read_bytes()).hexdigest()).encode()).hexdigest()
if WINDOW>10:
    raise ValueError("window mismatch")


def symbol(token):
    """Collapse words outside all lexical addresses, preserving the hour-number predicate."""
    if not isinstance(token,str) or not TOKEN.fullmatch(token):
        raise ValueError("one normalized token expected")
    if len(token)<=LENGTH and token in VOCAB:
        return token
    return DIGIT if token.isdigit() else OTHER


def _simple(c):
    return ord(c)<128 or 0x3400<=ord(c)<=0x9fff


def _normalized(fragments,stats,strict):
    # Split before ASCII and Unified Han starters. Neither can be the appended
    # second component of a canonical composition under the tested Unicode version.
    # Retain a segment across chunk boundaries. The compatibility fallback is explicit.
    pending=""
    raw_count=0
    for part in fragments:
        if type(part) is not str or raw_count+len(part)>16384:
            raise ValueError("text limit")
        raw_count+=len(part)
        for c in part:
            if _simple(c) and pending:
                yield from unicodedata.normalize("NFKC",pending).casefold()
                pending=""
            if len(pending)>=64:
                if strict:
                    raise ValueError("normalization segment exceeds the bounded domain")
                if stats is not None:
                    stats["fallback"]=True
            pending+=c.translate(SCRIPT)
    if pending:
        yield from unicodedata.normalize("NFKC",pending).casefold()


def token_source(text,stats=None):
    """Full text compatibility wrapper. Long normalization segments use more space."""
    return token_fragments((text,),stats=stats,strict=False)


def token_fragments(fragments,*,stats=None,strict=True):
    """Consume arbitrary string chunks and emit canonical lexical symbols.
    The bounded default rejects normalization segments longer than 64 code points.
    """
    if stats is not None:
        stats["fallback"]=False
    buf=""
    mode=0
    for ch in _normalized(fragments,stats,strict):
        kind=1 if "a"<=ch<="z" else 2 if "0"<=ch<="9" else 0
        if kind!=mode and buf:
            yield symbol(buf)
            buf=""
        mode=kind
        if mode:
            if len(buf)<=LENGTH:
                buf+=ch
        elif 0x3400<=ord(ch)<=0x9fff:
            yield symbol(ch)
    if buf:
        yield symbol(buf)


class Lexicon:
    __slots__=("tail","seen","remaining","n","fingerprint")

    def __init__(self):
        self.tail=()
        self.seen=set()
        self.remaining=0
        self.n=0
        self.fingerprint=bytes(32)

    def push(self,token):
        if self.n>=512:
            raise ValueError("parent token limit")
        current=symbol(token)
        last=self.tail[-1] if self.tail else ""
        win=(*self.tail,current)
        self.tail=win[1-WINDOW:]
        self.fingerprint=sha256(self.fingerprint+current.encode()).digest()
        self.n+=1
        row=np.zeros(7,np.uint8)
        local=set()
        for i in range(len(win)):
            key=win[i:]
            if key in LEGACY:
                np.maximum(row,LEGACY[key],out=row,casting="unsafe")
            local.update(FEATURES.get(key,()))
        if ((current in ("点","时") and (last.isdigit() or last in HOURS)) or
                (last=="at" and (current.isdigit() or current in NUMBER_WORDS))):
            local.add("specific_time")
        if self.remaining and local.intersection(("strong_set","request_remove")):
            self.seen.add(NEG)
        self.remaining=3 if "negate" in local else max(0,self.remaining-1)
        self.seen.update(local)
        return row,local


class Lane:
    """One state represents all hypotheses having an identical scalar stimulus history."""
    __slots__=("core","peak")

    def __init__(self):
        self.core=ExactStream()
        self.core._out.fill(0.)
        self.peak=0

    def fork(self):
        child=Lane()
        child.core._state=type(self.core._state).from_buffer_copy(bytes(self.core._state))
        child.core._out[:]=self.core._out
        child.peak=self.peak
        return child

    def feed(self,value):
        # Duplicate the same scalar in each role. Extract its original role at readout.
        self.core.feed_score(np.full(7,value,dtype=np.float64))
        self.peak=max(self.peak,value)


class Stream:
    """One pass over normalized tokens. decision() always means 'if the sentence ended now'."""
    __slots__=("lex","ids","lanes","work","max_lanes")

    def __init__(self):
        self.lex=Lexicon()
        self.ids=np.zeros(len(COLUMNS),np.uint16)
        self.lanes=[Lane()]
        self.work=0
        self.max_lanes=1

    def push(self,token):
        row,local=self.lex.push(token)
        values=projected(CANDIDATES,row[COLUMNS],local)
        # Keep equal histories together. Unequal ones can never reunite as full histories.
        codes,assignment=np.unique(self.ids*17+values,return_inverse=True)
        following=[]
        prev=-1
        for raw in codes:
            i=int(raw)//17
            parent=self.lanes[i]
            following.append(parent.fork() if i==prev else parent)
            prev=i
        for lane,code in zip(following,codes,strict=True):
            lane.feed(int(code)%17)
        self.ids=assignment.reshape(-1).astype(np.uint16)
        self.lanes=following
        self.work+=len(following)
        self.max_lanes=max(self.max_lanes,len(following))
        return self

    def feed(self,items):
        for token in items:
            self.push(token)
        return self

    def scores_if_unvetoed(self):
        """Return selected peaks and scores unless the extra 16-point veto short-circuits."""
        selected,veto=select_programs(self.lex.seen)
        if veto:
            return None
        chosen=[self.lanes[self.ids[j]] for j in selected]
        return (np.array([l.peak for l in chosen],dtype=np.float64),
                np.array([l.core._out[j] for j,l in enumerate(chosen)]))

    def decision(self):
        pair=self.scores_if_unvetoed()
        if pair is None:
            return -1
        peak,v=pair
        return f.choose(peak[None,:],v,WEIGHTS)

    def replay(self,items):
        """Recompute the final seven-column rows, including vetoed episodes.
        Verification is at iterator exhaustion. The caller supplies the second pass.
        """
        return replay(self.lex,items)

    def checkpoint(self):
        """Local same-ABI restart record. The checksum detects accidental corruption."""
        def pack(data):
            return base64.b64encode(data).decode("ascii")
        kernel=self.lanes[0].core._kernel
        payload=dict(model=ID,kernel=kernel.identity,plan=kernel.plan_sha,
            tail=self.lex.tail,events=sorted(self.lex.seen),remaining=self.lex.remaining,
            n=self.lex.n,fingerprint=self.lex.fingerprint.hex(),work=self.work,
            assignment=pack(self.ids.astype("<u2").tobytes()),
            lanes=[(l.peak,pack(bytes(l.core._state)),pack(l.core._out.tobytes())) for l in self.lanes])
        data=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
        return sha256(data).digest()+data

    @classmethod
    def restore(cls,record):
        if type(record) is not bytes or len(record)>1000000 or sha256(record[32:]).digest()!=record[:32]:
            raise ValueError("invalid checkpoint")
        obj=cls()
        p=json.loads(record[32:])
        kernel=obj.lanes[0].core._kernel
        if (p["model"]!=ID or p["kernel"]!=kernel.identity or p["plan"]!=kernel.plan_sha):
            raise ValueError("checkpoint identity")
        def unpack(text):
            return base64.b64decode(text,validate=True)
        obj.lex.tail=tuple(p["tail"])
        obj.lex.n=p["n"]
        obj.lex.seen=set(p["events"])
        obj.lex.remaining=p["remaining"]
        obj.lex.fingerprint=bytes.fromhex(p["fingerprint"])
        obj.work=p["work"]
        obj.ids=np.frombuffer(unpack(p["assignment"]),dtype="<u2").copy()
        if (not 0<=obj.lex.n<=512 or len(obj.lex.tail)!=min(obj.lex.n,WINDOW-1) or
            any(symbol(x)!=x for x in obj.lex.tail) or not obj.lex.seen.issubset(INDEX) or
            not 0<=obj.lex.remaining<=3 or len(obj.lex.fingerprint)!=32 or
            obj.ids.shape!=(len(COLUMNS),) or not 1<=len(p["lanes"])<=len(COLUMNS) or
            set(obj.ids.tolist())!=set(range(len(p["lanes"])))):
            raise ValueError("checkpoint dimensions")
        obj.lanes=[]
        for peak,state,output in p["lanes"]:
            lane=Lane()
            lane.peak=peak
            lane.core._state=type(lane.core._state).from_buffer_copy(unpack(state))
            lane.core._out[:]=np.frombuffer(unpack(output),dtype=np.float64)
            if lane.core.n!=obj.lex.n or not 0<=peak<=16 or not np.isfinite(lane.core._out).all():
                raise ValueError("lane data")
            obj.lanes.append(lane)
        obj.max_lanes=len(obj.lanes)
        return obj


def predict(text):
    return Stream().feed(token_source(text)).decision()


def summarize(items):
    """Lexical first pass without any HIA state bank."""
    summary=Lexicon()
    for token in items:
        summary.push(token)
    return summary


def replay(summary,items):
    """The input must be replayable. Consumers must finish verification before using output."""
    matrix=compile_rules(summary.seen)
    window=deque()
    fresh=Lexicon()
    for item in items:
        row,local=fresh.push(item)
        if local.intersection(("strong_set","request_remove")):
            for _,older in window:
                if "negate" in older:
                    older.add(NEG)
        window.append((row,local))
        if len(window)>3:
            yield projected(matrix,*window.popleft())
    if (fresh.n!=summary.n or summary.fingerprint!=fresh.fingerprint or
            fresh.seen!=summary.seen):
        raise ValueError("lexical replay mismatch")
    while window:
        yield projected(matrix,*window.popleft())
    if not fresh.n:
        yield np.zeros(7,np.uint8)



def replay_result(summary,items):
    """Low-memory exact path. The external source must supply the words again."""
    core=ExactStream()
    peak=np.zeros(7,np.uint8)
    block=np.empty((16,7))
    filled=0
    for row in replay(summary,items):
        np.maximum(peak,row,out=peak)
        block[filled]=row
        filled+=1
        if filled==16:
            core.feed_scores(block)
            filled=0
    if filled:
        core.feed_scores(block[:filled])
    return f.choose(peak[None,:],core.scores(),WEIGHTS),core.scores()


def predict_twice(text):
    summary=summarize(token_source(text))
    return replay_result(summary,token_source(text))[0]
