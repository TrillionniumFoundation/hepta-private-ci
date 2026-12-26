from dataclasses import dataclass,field

from ..direct_bitstar.reference import Board,route
from ..direct_cache.replay import MODES,audit
from ..direct_cache.wire import DOWN,UP,Prior,live,respond,source
from ..direct_moments.replay import delta,tick
from ..direct_shrink.schedule import roster
from ..direct_tree.replay import first_miss
from ..model import check
from .wire import LOSSES,POLICIES,Meter,accept,deliver,directions,opening


STAGES = ("prepare","upload","direction","audit")
FIELDS = ("upload","declared","holder","candidate","attempted","direction","repairs",
          "request","replacement","direction_total","fixed","total")


@dataclass
class Journal:
    upload: int = 0
    delivery: Meter = field(default_factory=Meter)
    confirmed: bool = False


def wave(plan,record,seq,policy,loss,previous,log,*,reply=respond):
    start = tick()
    check(loss in LOSSES and len(previous)==8,"scenario")
    order = roster(record.root)
    opening_items,common = [[source(v[d],d,i,seq) for i,v in enumerate(plan.links,1)] for d in (UP,DOWN)]
    root = previous[order[0]]
    peers = [previous[i] for i in order[1:]]
    if seq in (2,4):
        if loss=="root":
            root = None
        if loss=="before":
            peers[:2] = [None,None]
    prep = tick()
    uploads = [opening(item,policy,base) for item,base in zip(opening_items,peers,strict=True)]
    log.upload = sum(map(len,uploads))
    bodies,declared = zip(*(accept(data,i,seq,policy) for i,data in enumerate(uploads,1)),strict=True)
    collected = tick()
    if loss=="after" and seq in (2,4):
        peers[:2] = [None,None]
    # Only this root's prior copy and the actually parsed flags enter the choice.
    outgoing,absolute,tested = directions(common,policy,root,declared)
    results = deliver(common,outgoing,absolute,peers,log.delivery,reply=reply)
    installed = tick()
    fixed = audit(seq,plan.final,record,zip(bodies,results,strict=True),[v[2] for v in plan.links])
    check(fixed==840 and all([a,b]==link[:2] for a,b,link in zip(bodies,results,plan.links,strict=True)),
          "normalization")
    log.confirmed = True
    # Construct each real holder's next state from its received or local direction.
    earlier = [None]*8
    earlier[order[0]] = Prior(seq,common[0].current)
    for i,(owner,blob) in enumerate(zip(order[1:],results,strict=True),1):
        earlier[owner] = Prior(seq,source(blob,DOWN,i,seq).current)
    m = log.delivery
    attempts = len(m.request)
    bill = [log.upload,sum(declared),int(live(root,seq)),int(tested),m.attempted,sum(m.primary),
            attempts,sum(m.request),sum(m.response),m.total(),fixed,log.upload+m.total()+fixed]
    clock = [delta(start,prep),delta(prep,collected),delta(collected,installed),delta(installed,tick())]
    return earlier,bill,clock


def verify(data,seq,loss,policy,baseline):
    if not baseline:
        return
    paths = baseline["paths"]
    absolute = paths["normal"]["absolute"]["waves"][seq-1]
    check(data[0]==absolute[UP][-1]+7*int(policy=="version"),"upstream")
    if policy=="absolute" or loss=="root" and seq in (2,4):
        check(data[9]==absolute[DOWN][-1],"absolute direction")
    elif policy in ("optimistic","wide") or loss!="before":
        condition = "loss" if loss in ("before","after") else "normal"
        scheme = "wide" if policy=="wide" else "one"
        control = paths[condition][scheme]["waves"][seq-1][DOWN]
        check(data[4:9]==[control[2],control[0],*control[3:6]] and data[9]==control[-1],"prior charges")
    if policy in ("held","version") and loss!="after":
        check(data[9]<=absolute[DOWN][-1] and not data[6],"honored")
    if policy=="absolute" or policy=="held" and loss!="after":
        check(data[-1]<=paths["normal"]["absolute"]["fees"][seq-1],"absolute cap")


def replay(boards,route_plan,record,baseline,loss,policy):
    previous = [None]*8
    fees,elapsed = [],[]
    for seq,(board,expected) in enumerate(zip(boards,route_plan,strict=True),1):
        log = Journal()
        previous,info,times = wave(board.candidates[expected.root],expected,seq,policy,loss,previous,log)
        check(log.confirmed,"no echo")
        verify(info,seq,loss,policy,baseline)
        fees.append(info)
        elapsed.append(times)
    stop = first_miss([row[2] for row in record["ledger"]],[v[-1] for v in fees])
    return dict(waves=fees,stop=stop),elapsed


def panel(waves,prior=None,bit=None,old=None):
    start = tick()
    history = [[] for _ in range(8)]
    boards = [Board(t,w,history,prior,bit) for t,w in enumerate(waves,1)]
    completed = tick()
    results,clocks = [],[]
    for first in range(8):
        paths,timing = {},{}
        for mode in MODES:
            route_plan,record = route(boards,first,mode,prior)
            baseline = old[first][mode] if old else None
            if baseline:
                check(record["digest"]==baseline["digest"],"prediction trajectory")
            info,cl = {},{}
            for loss in LOSSES:
                info[loss],cl[loss] = {},{}
                for policy in POLICIES:
                    info[loss][policy],cl[loss][policy] = replay(boards,route_plan,record,baseline,loss,policy)
            paths[mode] = dict(paths=info,digest=record["digest"])
            timing[mode] = cl
        results.append(paths)
        clocks.append(timing)
    return results,dict(setup=delta(start,completed),roots=clocks)
