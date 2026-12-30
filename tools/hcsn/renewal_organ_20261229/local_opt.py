"""Minimax guarded transfer with a truthful-query-optimal order on local children."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import local_edit as v1


class Transfer(v1.Transfer):
    def _local_probe(self):
        if not (self.guard and self.lies):
            yield from super()._local_probe()
            return
        misses=[]
        for i in range(6):
            if not (yield (i,i)):misses.append(i)
        if len(misses)==1:
            z=misses[0]
            # Probe the prospective swap with the untested last coordinate.
            # After a yes, the local model has a unique candidate; certify its reverse.
            if (yield (z,6)):return
            # At this cut every globally feasible assignment has spent its single lie.
            if self._zero:raise ArithmeticError('zero-error state impossible')
            if (yield (6,z)):return
            # Both directions were denied. Only identity or a swap (z,k), k<6, remains.
            for k in range(6):
                if k!=z and (yield (z,k)):return
            return
        if not (yield (6,6)):misses.append(6)
        if len(misses)==1:
            # Only the last diagonal was negative.
            if (yield (6,6)):return
            for k in range(5):
                if (yield (6,k)):return
        elif len(misses)==3:
            x,y,z=misses
            if not (yield (x,y)):yield (x,z)

    def snapshot(self):
        state=super().snapshot()
        state['version']=2
        return state

    @classmethod
    def restore(cls,state):
        if (not isinstance(state,dict) or type(state.get('version')) is not int or
                state['version']!=2):raise ValueError('version')
        return super().restore(dict(state,version=1))
