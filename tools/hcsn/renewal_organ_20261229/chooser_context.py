"""Two independent HIA selectors keyed by the previous certified change class."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import chooser_gate as g


class ContextSelector(g.Selector):
    def __init__(self,parent,mode='bandit',seed=193,engine=None,M=None):
        engine=g.h.CarryAssembly() if engine is None else engine
        super().__init__(parent,mode,seed,engine,M)
        self.gates=[self.gate,g.Gate(seed^0x9EA1,mode=='bandit',engine,M)]
        self.context=1
        self.gate=self.gates[self.context]

    def begin(self):
        self.gate=self.gates[self.context]
        return super().begin()

    def finish(self):
        other=self.gates[1-self.context].rows
        o=super().finish()
        g.need(self.gates[1-self.context].rows==other,'inactive context modified')
        o['context']=self.context
        self.context=int(o['local'])
        return o

    def hia_rows(self):
        return tuple(gate.rows for gate in self.gates)
