"""Additional synthetic arm. A bare title must be confirmed against the same live draft."""
from dataclasses import dataclass
import re
from .draft import SimulatorSession,Ticket
from .policy import F,L,ZERO
from . import read as A

CORRECTION=re.compile(r'No,\s*the title is "([a-zA-Z][a-zA-Z .&-]{1,63})"\.',re.I)
STRONG=re.compile(r'^(?:the )?title is (.{1,65})$',re.I)
CONFIDENCE=('never','bare','always')


@dataclass(frozen=True,eq=False)
class Verify(Ticket):
    candidate:tuple=()


class Confirmation(SimulatorSession):
    def __init__(self,*,allow_simulation=False,budget=5,control='edited',scope='bare'):
        if control not in ('edited','improved_direct') or scope not in CONFIDENCE:
            raise ValueError('invalid control')
        super().__init__(allow_simulation=allow_simulation,budget=budget,
                         mode='edited' if control=='edited' else 'direct')
        self.scope=scope
        self.pending=()

    def _clear(self):
        super()._clear()
        self.pending=()

    def status(self,reason='read'):
        out=super().status(reason)
        out['pending_title']=bool(self.pending)
        if self.pending:
            out['complete']=False
            out['fields']=tuple(p for p in out['fields'] if p[0]!='title')
        return out

    def start(self,text,*,replace=None):
        A.validate(text)
        if self.rule and re.match(r'^I (?:want|need) a new (?:calendar event|alarm)\.?$',text,re.I):
            # Equal-length lexical alias preserves all evidence offsets.
            text='I set  '+text[7:]
        return super().start(text,replace=replace)

    def _value(self,i,text):
        if self.rule and i==2 and not A.collision(text):
            m=STRONG.fullmatch(text)
            if m:
                return {2:('bound',*m.span(1))}
        return super()._value(i,text)

    def revise(self,version,field,text):
        if self.pending:
            raise ValueError('pending title confirmation')
        return super().revise(version,field,text)

    def ask(self,version):
        self._is(version)
        if not self.pending:
            return super().ask(version)
        if self.ticket is not None:
            return self.ticket
        if (self.count>=self.budget or self.turn>=L['max_turns'] or
                self.board.tries[2]>=L['max_tries']):
            return None
        self.count+=1
        self.board.tries[2]+=1
        self.ticket=Verify(version,self.count,'title','Did you intend that as the title? '
                           'If not, give a corrected title in quotes.',candidate=self.pending)
        return self.ticket

    def reply(self,ticket,text):
        if not self.pending:
            out=super().reply(ticket,text)
            if (out['event']=='written' and ticket.field=='title' and self.scope!='never'
                    and (self.scope=='always' or not (A.QUOTED.search(text) or A.NAME.search(text)))):
                self.pending=self.board.rows[2][1:]
                return self.status('title_pending')
            return out
        if not isinstance(ticket,Verify) or ticket is not self.ticket or ticket.candidate!=self.pending:
            raise ValueError('stale confirmation')
        self._is(ticket.version)
        self._space()
        A.validate(text)
        m=CORRECTION.fullmatch(text)
        if A.stop(text) or A.collision(text):
            self.turn+=1
            return self.withdraw(ticket.version)
        if text.strip().casefold() in ('yes','yes.'):
            event='confirmed'
        elif m:
            self.board.write(self.turn,{2:('bound',*m.span(1))},replace=True)
            event='repaired'
        else:
            # No unconfirmed candidate escapes on a malformed answer.
            self.board.rows[2]=ZERO
            event='confirmation_refused'
        self.turn+=1
        self.pending=()
        self._advance()
        return self.status(event)
