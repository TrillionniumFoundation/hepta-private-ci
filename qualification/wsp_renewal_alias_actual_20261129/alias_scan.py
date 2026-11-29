"""Cached-score alias census; no scoring, hidden computation or optimizer."""
from fractions import Fraction
import hashlib
import io
from pathlib import Path
import numpy as np
import representation_alias as alias

CAP = 32 << 20


def count(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def original_scores(path, expected_sha, expected, work, budget):
    """Caller authenticates expected world/graph/Bank identities before this call."""
    count(work, budget, "score_archive_reads_attempted")
    if Path(path).is_symlink():
        raise ValueError("original regular score archive required")
    with Path(path).open("rb") as stream:
        raw = stream.read(CAP + 1)
    count(work, budget, "score_archive_bytes_read", len(raw))
    if len(raw)>CAP or hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError("original complete score archive differs; no forward fallback")
    count(work, budget, "score_archive_pins_verified")
    if not 1<=len(expected)<=32 or len({r["world_index"] for r in expected})!=len(expected):
        raise ValueError("complete unique requested worlds")
    scores = {}
    with np.load(io.BytesIO(raw),allow_pickle=False) as archive:
        for spec in expected:
            count(work,budget,"original_score_arrays_attempted")
            index=spec["world_index"]
            array=archive[str(index)+"/original_belief"]
            if (array.dtype!=np.dtype("<f8") or array.shape!=(spec["rows"],6)
                    or not np.isfinite(array).all()):
                raise ValueError("original complete six-score layout")
            words=np.ascontiguousarray(array,dtype="<f8").tobytes()
            if hashlib.sha256(words).hexdigest()!=spec["score_sha256"]:
                raise ValueError("original Bank complete six-score SHA differs")
            scores[index]=array.copy()
            count(work,budget,"original_score_arrays_verified")
            count(work,budget,"original_score_rows_verified",len(array))
    return scores


def census(graphs, hidden, terminal, work, budget):
    if not 1<=len(graphs)<=32 or len(graphs)!=len(hidden) or len(hidden)!=len(terminal):
        raise ValueError("complete bounded family")
    hgroups, fullgroups = {}, {}
    rows=0
    for graph, hs, bs in zip(graphs,hidden,terminal):
        if len(hs)!=len(bs) or len(hs)!=len(graph["states"]):
            raise ValueError("complete all-state rows")
        for node,(h,b) in enumerate(zip(hs,bs)):
            budget()
            hwords=alias.words(h,49);bwords=alias.words(b,3)
            if float(h[-1])!=1.:
                raise ValueError("original unit bias")
            mask=graph["masks"][node]
            if len(mask)!=6 or any(type(v) is not bool for v in mask):
                raise ValueError("complete legal mask")
            key=hwords+bwords+bytes([sum(1<<a for a,v in enumerate(mask) if v)])
            hgroups[hwords]=hgroups.get(hwords,0)+1
            fullgroups[key]=fullgroups.get(key,0)+1
            rows+=1
            count(work,budget,"census_rows_completed")
            count(work,budget,"census_words_completed",52)
            if rows>20000:
                raise ValueError("original alias core state cap")
    def report(groups):
        counts=list(groups.values())
        return dict(rows=rows,distinct_groups=len(counts),
            repeated_groups=sum(n>1 for n in counts),
            rows_in_repeated_groups=sum(n for n in counts if n>1),
            collision_pairs=sum(n*(n-1)//2 for n in counts))
    return dict(complete=True,H49=report(hgroups),full417=report(fullgroups),
        collision_counts_are_not_conflict_counts=True)


def diagnose_family(graphs, hidden, terminal, work, budget=lambda: None):
    complete=census(graphs,hidden,terminal,work,budget)
    if complete["full417"]["repeated_groups"]==0:
        return dict(status="NO_ALIAS_CANDIDATE",census=complete,certificate=None,
            replay=None,representation_completeness_proved=False)
    weights=[Fraction(1,len(graphs))]*len(graphs)
    first,second=work.setdefault("diagnose",{}),work.setdefault("verify",{})
    count(work,budget,"formal_diagnoses_attempted")
    certificate=alias.diagnose(graphs,hidden,terminal,weights,first,budget)
    count(work,budget,"formal_diagnoses_completed")
    count(work,budget,"complete_replays_attempted")
    replay=alias.verify(graphs,hidden,terminal,weights,certificate,second,budget)
    count(work,budget,"complete_replays_completed")
    return dict(status=certificate["status"],census=complete,certificate=certificate,
        replay=replay,representation_completeness_proved=False,
        first_witness_only=True)
