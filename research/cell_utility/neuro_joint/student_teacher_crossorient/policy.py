"""Decisions over an authorized three-record prefix only. The alias pair and plurals are known."""
from ..student_teacher_crosscell.policy import GROUPS,grammar,simple,projected

UNKNOWN=-1
ALIASES=("withdraw","surrender")
SLOTS=(0,1)
ORIENTATIONS=(UNKNOWN,0,1)


def check(ok):
    if not ok:
        raise ValueError("invalid equipment inference")


def profile(text,items):
    words=text.split()
    if words[0] not in ALIASES:
        return ()
    out=[]
    for row in items:
        match=int(words[-1] in (row.title,row.place))
        # A complement row votes for the opposite status only in the balanced service.
        vote=ALIASES.index(words[0])^int(not row.pending)^(1-match)
        out.append((match,vote))
    return tuple(out)


def proof(prefix,direct=False):
    """A pair on one side with equal status proves that side is homogeneous."""
    for side in ((1,) if direct else (0,1)):
        hints=[vote for label,vote in prefix if label==side]
        if len(hints)==2 and hints[0]==hints[1]:
            return hints[0]
    return UNKNOWN


def follow(prefix,direct=False):
    # Paid calibration after the second call for details.
    check(len(prefix)==2)
    (a,x),(b,y)=prefix
    if direct:
        return a!=b
    return a!=b and x==y


def choose(text,roster,items,prior):
    check(len(items)==3 and prior in ORIENTATIONS)
    p=profile(text,items)
    if not p:
        return grammar(text,roster,items)
    matching=tuple(i for i,(used,vote) in enumerate(p) if used)
    check(matching)
    # A single visible match is always the only viable singleton. No evidence is needed.
    if len(matching)==1 or proof(p)!=UNKNOWN:
        return GROUPS.index(matching)
    wanted=matching[0] if prior==UNKNOWN else next(i for i in matching if p[i][1]==prior)
    return GROUPS.index((wanted,))


def quantity(text,roster,items):
    # The old attribute rule knows the plural position but no status synonyms.
    return simple(projected(text,roster,items)[0])


def merge(messages):
    # Epoch and vocabulary are shared out of band. Conflict or no evidence -> unknown.
    check(messages and all(len(v)==1 and v[0]<=2 for v in messages))
    seen={v[0]-1 for v in messages if v[0]}
    return next(iter(seen)) if len(seen)==1 else UNKNOWN


def encode(state):
    check(state in ORIENTATIONS)
    return bytes([state+1])
