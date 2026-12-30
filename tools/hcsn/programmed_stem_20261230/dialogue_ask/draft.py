"""Local simulation capability. A valid ticket is a live object, never a string from user text."""
from dataclasses import dataclass
from .policy import W,L,F,C,R,Board
from . import read as A
from dialogue_cell import state as S
from dialogue_cell.guard import Guarded

MODES=('direct','weighted_rules','flat','no_retry','edited')


@dataclass(frozen=True,eq=False)
class Version:
    generation:int
    revision:int


@dataclass(frozen=True,eq=False)
class Ticket:
    version:Version
    serial:int
    field:str
    question:str
    authority:str='DENY_ALL'
    executed:bool=False


class SimulatorSession:
    """One caller-owned, offline simulation only. Not a serializable session or access check."""
    def __init__(self,*,allow_simulation=False,budget=5,mode='edited'):
        if allow_simulation is not True:
            raise PermissionError('simulation not authorized')
        if type(budget) is not int or not 0<=budget<=L['max_questions'] or mode not in MODES:
            raise ValueError('invalid budget or control')
        self.mode=mode
        self.rule=mode in ('direct','weighted_rules')
        self.flat=mode in ('direct','flat')
        self.budget=budget
        self.count=self.turn=self.wait=0
        self.current=self.ticket=self.board=None
        self.generation=0

    def status(self,reason='read'):
        return dict(event=reason,version=self.current,questions=self.count,
                    task=self.board.task if self.board else -1,
                    complete=bool(self.board and self.board.complete()),
                    fields=self.board.snapshot() if self.board else (),
                    authority='DENY_ALL',executed=False)

    def _is(self,version):
        if version is None or version is not self.current:
            raise ValueError('stale or foreign version')

    def _clear(self):
        self.current=self.ticket=self.board=None
        self.wait=0

    def _advance(self):
        self.ticket=None
        self.current=Version(self.generation,self.current.revision+1)
        self.wait=0

    def _space(self):
        if self.turn>=L['max_turns']:
            raise ValueError('session full')

    def start(self,text,*,replace=None):
        A.validate(text)
        self._space()
        if self.current is not None or replace is not None:
            self._is(replace)
        task=A.rule(text) if self.rule else Guarded().feed('USER',text)['index']
        if task not in R or A.stop(text) or A.OUT.search(text):
            return self.status('start_refused')
        board=Board(task)
        board.write(self.turn,A.witnesses(task,text,direct=self.rule))
        self._clear()
        self.turn+=1
        self.generation+=1
        self.board=board
        self.current=Version(self.generation,0)
        return self.status('opened')

    def ask(self,version):
        self._is(version)
        if self.ticket is not None:
            return self.ticket
        if self.count>=self.budget or self.turn>=L['max_turns']:
            return None
        i=self.board.choose(self.flat)
        if i is None:
            return None
        self.count+=1
        self.board.tries[i]+=1
        if self.mode=='no_retry':
            self.board.tries[i]=L['max_tries']
        self.ticket=Ticket(self.current,self.count,F[i],W['ask'][i])
        return self.ticket

    def withdraw(self,version):
        self._is(version)
        self._clear()
        return self.status('withdrawn')

    def elapse(self,version):
        self._is(version)
        self.wait+=1
        if self.wait>=L['max_wait']:
            self._clear()
            return self.status('forgotten')
        return self.status('waiting')

    def _value(self,i,text):
        if A.collision(text):
            return {}
        got=A.witnesses(self.board.task,text,1<<i,local=True,direct=self.rule)
        strong={j:z for j,z in got.items() if z[0]!='prior'}
        if set(strong)!={i}:
            return {}
        if not self.rule:
            # This readout checks the hand-selected task. It is not a free classification.
            S.write(text,self.board.task)
        return {i:('bound',*strong[i][1:])}

    def reply(self,ticket,text):
        if self.ticket is None or ticket is not self.ticket:
            raise ValueError('stale, repeated or foreign reply')
        self._is(ticket.version)
        self._space()
        A.validate(text)
        if A.stop(text):
            self.turn+=1
            return self.withdraw(ticket.version)
        i=F.index(ticket.field)
        found=self._value(i,text)
        self.board.write(self.turn,found)
        self.turn+=1
        self._advance()
        return self.status('written' if found else 'value_refused')

    def revise(self,version,field,text):
        # Explicit caller correction, separate from unsolicited or multi-field answers.
        self._is(version)
        self._space()
        A.validate(text)
        i=F.index(field)
        if i not in R[self.board.task]:
            raise ValueError('outside task')
        found=self._value(i,text)
        if not found:
            return self.status('revision_refused')
        self.board.write(self.turn,found,replace=True)
        self.turn+=1
        self._advance()
        return self.status('corrected')
