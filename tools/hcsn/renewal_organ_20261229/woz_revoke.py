"""Controlled English revocation syntax. All other messages use the old arm."""
import re
import woz_system as parent
import woz_revoke_core as core

DOM=('restaurant','hotel','train')
SLOT=({'day':0,'date':0,'people':1,'party size':1,'time':2},
      {'day':3,'date':3,'people':4,'party size':4,'stay':5,'nights':5},
      {'day':6,'date':6,'people':7,'party size':7})
D=r'(?:restaurant|hotel|train)'
NAME=r'(?:(?:the|my) )?('+D+r')'
CLOSE=re.compile(r'cancel '+NAME+r'(?: (booking|reservation|ticket|tickets|table|room))?')
SCOPE=re.compile(r'(expire|reopen) '+NAME+r' scope')
CHANGE=re.compile(r'switch from '+NAME+r' to '+NAME)
SINGLE=re.compile(r'(erase|clear|reopen) '+NAME+r' (day|date|people|party size|time|stay|nights)')


def command(text):
    """Match a whole directive only. No substring trigger or guessed referent."""
    if type(text) is not str or len(text)>128 or not text.isascii() or not text.isprintable():
        return None
    s=' '.join(text.lower().split())
    s=re.sub(r'[.!]$','',s)
    s=re.sub(r'^please ','',s)
    m=CLOSE.fullmatch(s)
    if m:
        domain=DOM.index(m[1])
        if m[2] in (None,'booking','reservation') or m[2] in (('table',),('room',),('ticket','tickets'))[domain]:
            return core.control(core.CANCEL,domain)
    m=SCOPE.fullmatch(s)
    if m:
        return core.control(core.EXPIRE if m[1]=='expire' else core.REOPEN,DOM.index(m[2]))
    m=CHANGE.fullmatch(s)
    if m and m[1]!=m[2]:
        return core.control(core.SWITCH,DOM.index(m[1])*3+DOM.index(m[2]))
    m=SINGLE.fullmatch(s)
    if m:
        index=SLOT[DOM.index(m[2])].get(m[3])
        if index is not None:
            return core.control(core.UNSEAL if m[1]=='reopen' else core.ERASE,index)
    return None


def request(text,previous=''):
    packet=command(text)
    return packet if packet is not None else bytes([parent.hint(previous)])+parent.event(text)


def visible(body):
    return parent.visible(core.unpack(body)[0])


class Revocable:
    """Trusted ordered in-memory replay. No implicit restoration of old slots."""
    def __init__(self,engine):
        self.engine=engine
        self.body=core.ZERO
        self.status='empty'

    def step(self,packet):
        self.body,self.status=core.consume(self.engine,self.body,packet)
        return visible(self.body)

    def turn(self,text,previous=''):
        return self.step(request(text,previous))

    def expire(self,domain):
        return self.step(core.control(core.EXPIRE,DOM.index(domain)))

    def split(self,cold=False):
        obj=Revocable(self.engine)
        if not cold:
            obj.body=self.body
        return obj


def replay(engine,rows):
    agent=Revocable(engine)
    for uid,first,line,previous in rows:
        if first:
            agent=Revocable(engine)
        yield uid,agent.turn(line,previous)
