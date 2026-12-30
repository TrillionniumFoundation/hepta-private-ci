"""Optional adapter for a copy of the av_selection.py loop.
Change only the selector constructor to av_period_adapter.Selector. In this adapter
'before' and 'after' are lag bit sets, not probability levels. Label new results separately.
The original loop's post-hoc scoring is outside the agent and never updates its state.
"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from av_posterior_gate import PosteriorSelector


class Selector(PosteriorSelector):
    def __init__(self,parent,mode='bandit',seed=6179,engine=None):
        # A compatibility argument only. The online controller makes deterministic decisions.
        super().__init__(parent,mode,engine=engine)

    @property
    def gate(self):
        return self

    def finish(self):
        info=super().finish()
        return dict(info,level=info['lag_mask'],new_level=info['after'])


if __name__=='__main__':
    import json
    from av_period_gate import g,need
    parent=tuple(range(7))
    s=Selector(parent,mode='truth',seed=6179,engine=g.h.CarryAssembly())
    stats=dict(generations=0,prefix_restarts=0,queries=0,changes=0)
    for t in range(64):
        target=parent if (t//16)%2==0 else parent[1:]+parent[:1]
        before=s.hia_rows()
        arm=s.begin()
        while (q:=s.next_query()) is not None:
            i,j=q
            need(before==s.hia_rows(),'premature edit')
            s.observe(target[i]==j)
            if s._running.calls==4:
                old=s._running
                resumed=type(old).restore(json.loads(json.dumps(old.snapshot())))
                need(resumed.next_query()==old.next_query() and resumed.history==old.history,'prefix')
                s._running=resumed
                stats['prefix_restarts']+=1
        x=s.finish()
        need(arm==x['action'] and s.parent==target and not x['replayed_queries'],'trajectory')
        stats['queries']+=x['cost']
        stats['changes']+=int(x['new_level']!=x['level'])
        stats['generations']+=1
        parent=s.parent
    need(s.gate.engine.calls==128,'HIA calls')
    print(json.dumps(dict(stats,interpreter_calls=s.gate.engine.calls,external_actions=0),sort_keys=True))
