"""Resolve a correction that mentions cancellation with a new clock, without granting authority."""
from turn_patch import NAMES,parts
from turn_transaction import infer as original
DISCARD=1<<NAMES.index("discard")
FRESH=1<<NAMES.index("fresh")


def adapt(seq):
    for user,u,v,values,hits,q in seq:
        if user and hits&DISCARD and hits&FRESH and len({n for n,_ in values})==1:
            # Only the event leading to whole-request removal is suppressed.
            # Raw cancellation still vetoes consent in turn_transaction.
            hits&=~DISCARD
        yield user,u,v,values,hits,q


def evaluate(history,text,mask,mode="theta"):
    return original(adapt(parts(history,text)),mask,mode)
