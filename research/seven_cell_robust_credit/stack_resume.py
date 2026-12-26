"""Resolve an interrupted local batch from *previously confirmed* numerical receipts only.

The caller owns the journal, authenticates the receipt and serializes this subject.
No service side effect, price calculation, signing or reordering is performed here.
"""
from dataclasses import dataclass
import os
from pathlib import Path
from signed_learn import Training,anchor,check,exchange,path_at,pin,ROW


@dataclass(frozen=True)
class Confirmed:
    subject: int
    count: int
    previous: str
    value: bytes


def settle(api,folder:Path,claim:Confirmed):
    """Return the exact same transition on every identical replay.

    A missing claim is unresolved. A conflicting, truncated, missing-prefix or
    later checkpoint is refused. Only the uniquely absent intended slot may
    be filled. Keep the original exchange() entry point strictly create-only.
    """
    check(type(claim) is Confirmed and type(claim.subject) is int and type(claim.count) is int,"confirmed frame")
    subject,j=claim.subject,claim.count
    check(1<=subject<=24000 and 0<=j<16 and type(claim.value) is bytes and len(claim.value)==ROW.size,
          "confirmed unit")
    check(folder.is_dir() and not folder.is_symlink(),"subject directory")
    prefix=anchor(subject)
    slots={path_at(folder,n) for n in range(1,j+1)}
    after=path_at(folder,j+1)
    observed=set(folder.glob("*.checkpoint"))
    check(observed==slots or observed==slots|{after},"single intended transition")
    check(all(p.is_file() and not p.is_symlink() for p in observed),"checkpoint kind")
    if j:
        prefix=path_at(folder,j).read_bytes()
    model=Training(api,subject)
    model.restore(prefix,j,claim.previous)
    for n in range(1,j):
        length=len(anchor(subject))+n*ROW.size
        check(path_at(folder,n).read_bytes()==prefix[:length],"complete matching prefix")
    model.advance(claim.value)
    expected=model.summary()
    if after in observed:
        check(after.read_bytes()==model.chain,"inconsistent prior completion")
        # Interruption can occur after create-only publication but before
        # the directory sync. Finish that durability step before acknowledging.
        with after.open("rb") as f:
            os.fsync(f.fileno())
        d=os.open(folder,os.O_DIRECTORY|os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
        outcome="read"
    else:
        check(exchange(api,folder,subject,j,claim.previous,"append",claim.value)==expected,"exact append")
        outcome="append"
    actual=exchange(api,folder,subject,j+1,pin(model.chain),"read",b"")
    check(expected==actual,"confirmed state")
    return outcome,actual
