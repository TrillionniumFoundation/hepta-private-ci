"""Text-side adapter for woz_system_core. No saved words, raw prompts or links."""
import re
import woz_cell as cell
import woz_system_core as core

DAY_Q=re.compile(r'\b(?:which|what) day\b')
SHORT=re.compile(r'(?:(?:yes|no)[, ]+)?('+cell.NUM_RE+r')(?:[, ]+please)?[.!]?')
SCOPE=re.compile(r'\b(?:hotel|restaurant|train|ticket|table|dinner|room|night)s?\b')


def hint(previous):
    """24 equivalence classes, independent of the current speaker or payload."""
    p=cell.compact(previous)
    old=cell.mentions(p)
    domain=old[-1]+1 if old else 0
    ask=2 if re.search(cell.ASK_STAY,p) else 1 if re.search(cell.ASK_COUNT,p) else 0
    return 6*domain+2*ask+int(bool(DAY_Q.search(p)))


def exemplar(code):
    """One synthetic representative per old-prompt class for reference replay."""
    if type(code) is not int or not 0<=code<24:
        raise ValueError('prompt')
    domain,k=divmod(code,6)
    return ' '.join((('','restaurant','hotel','train')[domain],
                     ('','How many people?','How long?')[k//2],
                     ('','Which day?')[k%2])).strip()


def event(text):
    """Pure lexical adapter. Does not see the previous SYSTEM or stored fields."""
    s=cell.compact(text)
    mentioned=cell.mentions(s)
    domain=mentioned[-1]+1 if mentioned else 0
    direct=cell.fields(s,'')
    m=SHORT.fullmatch(s)
    short=cell.number(m[1]) if m else 0
    if short and any(direct):
        raise ValueError('changed lexer, short collision')
    allow=not re.search(cell.NEG,s) and not (re.search(cell.OTHER,s) and not SCOPE.search(s))
    flags=[allow,re.search(cell.BOOK,s),re.search(cell.SAME_DAY,s),re.search(cell.SAME_PEOPLE,s)]
    return core.event_bytes(direct+(short,domain)+tuple(int(bool(v)) for v in flags))


def visible(raw):
    return cell.visible(core.unpack(raw)[0])


class System:
    """One instance per conversation. checkpoint() can survive another SYSTEM."""
    def __init__(self,engine):
        self.engine=engine
        self.reset()

    def reset(self):
        self.raw=core.EMPTY
        self.pending=0

    def system(self,previous):
        self.pending=hint(previous)

    def user(self,text):
        self.raw=core.advance(self.engine,self.raw,self.pending,event(text))
        self.pending=0
        return visible(self.raw)

    def turn(self,text,previous):
        self.system(previous)
        return self.user(text)

    def checkpoint(self):
        return core.suspend(self.raw,self.pending)

    def ready(self):
        return core.prepare(self.raw,self.pending)

    @classmethod
    def restore(cls,engine,snapshot):
        new=cls(engine)
        new.raw,new.pending=core.resume(snapshot)
        return new

    def split(self,cold=False):
        return System(self.engine) if cold else self.restore(self.engine,self.checkpoint())


def replay(engine,rows):
    """Yield (UID, visible_fields) in the order of woz_predict.messages(...)."""
    arm=System(engine)
    for uid,first,line,previous in rows:
        if first:
            arm.reset()
        yield uid,arm.turn(line,previous)
