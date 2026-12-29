"""Exhaustive cooperative two-writer publication model. No file or process operations."""
from collections import Counter, deque
from dataclasses import dataclass, replace
import json


TARGET = ("N", "O")
LOCKED = {"written", "replaced", "synced"}
LEASE = {"handshake", "pinned", "read"}


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


@dataclass(frozen=True)
class Writer:
    phase: str = "idle"
    expected: tuple = ()
    cut: str = ""
    result: str = ""
    same_payload_stale: bool = False


@dataclass(frozen=True)
class State:
    # History is proof-only; the visible pointer is its length and last version.
    history: str
    writers: tuple = (Writer(), Writer())
    temp: tuple = ()
    reader: str = "idle"
    pinned: tuple = ()
    consumed: tuple = ()
    superseded_at_use: bool = False
    files: str = "ON"
    probe: str = ""
    swept: bool = False

    def head(self):
        return (len(self.history),self.history[-1])

    def set_writer(self,index,writer,**updates):
        values = list(self.writers)
        values[index] = writer
        return replace(self,writers=tuple(values),**updates)


def exclusive(s):
    return [i for i,w in enumerate(s.writers) if w.phase in LOCKED]


def recovering(s):
    return [i for i,w in enumerate(s.writers) if w.phase=="recover"]


def grant_gc(s):
    # A caller precondition, not a lease on staged files. Only invoke the
    # opportunistic collector if no future fresh N request needs an idle N.
    w = s.writers[0]
    return (s.head()[1]=="N" or (s.reader in LEASE and s.pinned[1]=="N")
            or w.phase=="done" or bool(w.expected and w.expected!=s.head()))


def sweep(s, last):
    if s.head()[1]=="N":
        outcome = "current"
    elif s.reader in LEASE and s.pinned[1]=="N":
        outcome = "busy"
    else:
        outcome = "removed" if "N" in s.files else "absent"
    files = "O" if outcome=="removed" else s.files
    return ("GC." + ("final." if last else "") + outcome,
            replace(s,files=files,probe=s.probe if last else outcome,swept=last))


def moves(s, barrier):
    if s.swept:
        return
    owner = exclusive(s)
    lost = recovering(s)
    # Pin and hold the shared gate through handoff. Existing reader leases
    # survive pointer changes and may be released while a writer holds the gate.
    if s.reader=="idle" and not owner:
        yield "R.pin", replace(s,reader="handshake",pinned=s.head())
    elif s.reader=="handshake":
        yield "R.ack", replace(s,reader="pinned")
    elif s.reader=="pinned":
        yield "R.consume", replace(s,reader="read",consumed=s.pinned,
                                      superseded_at_use=s.head()!=s.pinned)
    elif s.reader=="read":
        yield "R.release", replace(s,reader="released")

    if owner:
        i, = owner
        w = s.writers[i]
        target = TARGET[i]
        if not w.cut:
            yield target+".exit."+w.phase, s.set_writer(i,replace(w,phase="recover",cut=w.phase))
        if w.phase=="written":
            seq, name = s.temp
            check(seq==len(s.history)+1 and name==target,"prepared next decision")
            yield target+".replace",s.set_writer(i,replace(w,phase="replaced"),
                                               history=s.history+name,temp=())
        elif w.phase=="replaced":
            yield target+".sync",s.set_writer(i,replace(w,phase="synced"))
        else:
            yield target+".ack",s.set_writer(i,replace(w,phase="done",result="published"))
        return

    # A snapshot is one shared read. Two reads of immutable state commute.
    for i,w in enumerate(s.writers):
        if w.phase=="idle":
            yield TARGET[i]+".snapshot",s.set_writer(i,Writer("ready",s.head()))
    if s.reader=="handshake":
        return

    # The supervisor schedules reconciliation before further exclusive work.
    if lost:
        i, = lost
        w = s.writers[i]
        yield TARGET[i]+".recover."+w.cut,s.set_writer(i,replace(w,phase="ready"),temp=())
        return

    if not barrier or all(w.expected for w in s.writers):
        for i,w in enumerate(s.writers):
            if w.phase!="ready":
                continue
            target = TARGET[i]
            if w.expected != s.head():
                yield target+".stale",s.set_writer(i,replace(w,phase="done",result="stale",
                    same_payload_stale=s.head()[1]==w.expected[1]))
            else:
                check(target in s.files and not s.temp,"prepared target and free stage")
                yield target+".write",s.set_writer(i,replace(w,phase="written"),
                                                  temp=(len(s.history)+1,target))
    if not s.probe and grant_gc(s):
        yield sweep(s,False)
    if s.probe and s.reader=="released" and all(w.phase=="done" for w in s.writers):
        yield sweep(s,True)


def invariant(s):
    owners, lost = exclusive(s),recovering(s)
    check(len(owners)+len(lost)<=1,"one exclusive writer or one recovery")
    check(not owners or s.reader!="handshake","exclusive gate")
    check(s.head()[1] in s.files and "O" in s.files,"current and rollback retained")
    commits = s.history[1:]
    check(len(commits)<=2 and len(set(commits))==len(commits),"one replacement per writer")
    for pos,version in enumerate(commits,1):
        w = s.writers[TARGET.index(version)]
        check(w.expected==(pos,s.history[pos-1]),"one successful decision for each exact parent")
    prepared = ()
    for i,w in enumerate(s.writers):
        if w.expected:
            gen,tag = w.expected
            check(1<=gen<=len(s.history) and s.history[gen-1]==tag,"snapshot history")
        if w.phase=="written" or (w.phase=="recover" and w.cut=="written"):
            prepared = (len(s.history)+1,TARGET[i])
            check(w.expected==s.head(),"before replacement")
        if w.phase=="done":
            if w.result=="published":
                check(TARGET[i] in commits,"no premature acknowledgment")
            else:
                check(w.expected!=s.head(),"stale parent")
    check(s.temp==prepared,"only an unrenamed write leaves a stage")
    if s.pinned:
        gen,tag = s.pinned
        check(s.history[gen-1]==tag,"historical reader identity")
        if s.reader in LEASE:
            check(tag in s.files,"leased body still available")
        if s.reader=="handshake":
            check(s.pinned==s.head(),"shared gate protects handoff")
    if s.reader in ("read","released"):
        check(s.consumed==s.pinned,"reader uses pinned version")
    if s.swept:
        check(s.files==("ON" if s.head()[1]=="N" else "O"),"exact final inventory")
        check(not s.temp and s.reader=="released" and not owners and not lost,"quiescent")
        check(all(w.phase=="done" for w in s.writers),"both writers finished")
        check(len(commits)==len({w.expected for w in s.writers}),"one publication per distinct parent")
        for i,w in enumerate(s.writers):
            if w.cut in ("replaced","synced"):
                check(w.result=="stale" and TARGET[i] in commits,"post-replace retry no-op")


def check_step(a,action,b):
    if action.endswith(".replace"):
        check(b.history==a.history+action[0] and b.head()==a.temp,"only rename advances")
    else:
        check(a.history==b.history,"single decision point")
    if ".recover." in action:
        check(not b.temp and a.head()==b.head(),"no promotion from temporary file")
    if a.files != b.files:
        check(action.startswith("GC.") and a.head()[1]=="O" and a.files=="ON" and
              not (a.reader in LEASE and a.pinned[1]=="N"),"unleased inactive new body only")
    if a.pinned:
        check(a.pinned==b.pinned,"immutable pin")


def explore(start,barrier):
    initial = State(start)
    todo = deque([initial])
    degree = Counter({initial:0})
    arcs = {}
    labels = Counter()
    while todo:
        s = todo.popleft()
        invariant(s)
        edges = list(moves(s,barrier))
        arcs[s] = edges
        check(bool(edges) != s.swept,"terminal iff final collection")
        for label,t in edges:
            check_step(s,label,t)
            labels[label] += 1
            if t not in degree:
                todo.append(t)
            degree[t] += 1

    # Count distinct schedules with integer multiplicities even after states join.
    paths = Counter({initial:1})
    todo.append(initial)
    finished = Counter()
    buckets = {k:Counter() for k in ("publication_order","pinned","probe","cuts","crashes")}
    processed = terminal = 0
    while todo:
        s = todo.popleft()
        processed += 1
        ways = paths[s]
        if s.swept:
            terminal += 1
            finished["all"] += ways
            buckets["publication_order"][s.history[1:]] += ways
            buckets["pinned"][s.pinned[1]] += ways
            buckets["probe"][s.probe] += ways
            buckets["crashes"][str(sum(bool(w.cut) for w in s.writers))] += ways
            for w in s.writers:
                if w.cut:
                    buckets["cuts"][w.cut] += ways
            if s.pinned != s.head():
                finished["pin_older_than_final"] += ways
            if s.head()[1]==start:
                check(s.head() != initial.head(),"same body, later generation")
                finished["initial_bytes_later_generation"] += ways
            if s.probe=="busy":
                check(s.pinned[1]=="N","a busy collector saw a lease on N")
                if s.head()[1]=="O":
                    check(s.files=="O","unreferenced after release")
                    finished["busy_then_removed"] += ways
                else:
                    check(s.files=="ON","reactivated new body retained")
                    finished["busy_then_reactivated"] += ways
            if s.superseded_at_use:
                finished["consumed_prior_generation"] += ways
            if any(w.same_payload_stale for w in s.writers):
                finished["stale_with_same_version_name"] += ways
            if barrier:
                check(len(s.history)==2,"exactly one publication after common snapshot")
        for _,t in arcs[s]:
            degree[t] -= 1
            paths[t] += ways
            if not degree[t]:
                todo.append(t)
    check(processed==len(arcs) and terminal>0,"finite DAG, no uncompleted sink")
    for key,counts in buckets.items():
        if key!="cuts":
            check(sum(counts.values())==finished["all"],"complete schedule partition")
    check(set(buckets["cuts"])==LOCKED and set(buckets["crashes"])=={"0","1","2"},
          "covered exits")
    check(sum(buckets["cuts"].values())==sum(int(k)*v for k,v in buckets["crashes"].items()),
          "cut multiplicity")
    reachable = {}
    def continuations(state):
        if state not in reachable:
            reachable[state] = 1 if state.swept else sum(continuations(child) for _,child in arcs[state])
        return reachable[state]
    check(continuations(initial)==finished["all"] and len(reachable)==processed,
          "suffix and prefix schedule counts agree")
    return dict(states=processed,transitions=sum(labels.values()),terminal_states=terminal,
                edge_counts=dict(labels),schedules=dict(finished),partitions=buckets)


def run():
    cases = {}
    for start in ("O","N"):
        for barrier in (True,False):
            name = start+("_shared_parent" if barrier else "_independent_snapshots")
            cases[name] = explore(start,barrier)
    return dict(model="cooperative-gated-publication-v1",cases=cases,
                totals={k:sum(x[k] for x in cases.values()) for k in
                        ("states","transitions","terminal_states")},
                schedules_across_tagged_cases=sum(x["schedules"]["all"]for x in cases.values()),
                physical_io=False,power_loss=False,production_qualification=False)


if __name__ == "__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
