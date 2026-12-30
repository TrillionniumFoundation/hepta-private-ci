"""Finite, asynchronous safety check. No physical time or event fairness assumption."""
from collections import deque
import json


def explore(unsafe):
    # Per reader: phase, old-version grants, settled at origins. Phases 0..4
    # are two reserves and two validations. 5 and 6 mean consumed or aborted.
    init = (0, 0, ((0,0,0), (0,0,0)))
    paths = {init: []}
    queue = deque([init])
    bad = None
    transitions, consumes, pending = 0, 0, 0
    while queue:
        src = queue.popleft()
        cuts, ack, entries = src
        def add(dest, op):
            nonlocal transitions
            transitions += 1
            if dest not in paths:
                paths[dest] = paths[src]+[op]
                queue.append(dest)
        for h in range(2):
            bit = 1<<h
            if not cuts & bit:
                add((cuts | bit, ack, entries), f'cut{h}')
            elif not ack & bit:
                held = any((old & bit) and not (seen & bit) for _,old,seen in entries)
                if held:
                    pending += 1
                if not held or unsafe:
                    add((cuts, ack | bit, entries), f'ack{h}')
        for r,(phase,old,seen) in enumerate(entries):
            def move(a,b,c,op):
                changed = list(entries)
                changed[r] = (a,b,c)
                add((cuts,ack,tuple(changed)), f'r{r}.{op}')
            if phase <= 4:
                # A process can fail before durable use. Upon reopening, it aborts.
                move(6,old,seen,'abort')
            if phase < 2:
                bit = 1<<phase
                move(phase+1, old | (bit & ~cuts), seen, f'reserve{phase}')
            elif phase < 4:
                bit = 1<<(phase-2)
                if not (old & cuts & bit):
                    move(phase+1,old,seen,f'validate{phase-2}')
            elif phase == 4:
                consumes += 1
                if old & ack and bad is None:
                    bad = paths[src]+[f'r{r}.consume_old_after_ack']
                move(5,old,seen,'consume')
            else:
                for h in range(2):
                    if not seen & (1<<h):
                        move(phase,old,seen | (1<<h),f'settle{h}')
    return dict(states=len(paths), transitions=transitions, consumes=consumes,
                blocked_ack_cases=pending, counterexample=bad)


def main():
    guarded, early = explore(False), explore(True)
    assert guarded['consumes'] > 0 and guarded['blocked_ack_cases'] > 0
    assert guarded['counterexample'] is None and early['counterexample']
    print(json.dumps(dict(guarded=guarded, early_ack=early), indent=2, sort_keys=True))


if __name__=='__main__':
    main()
