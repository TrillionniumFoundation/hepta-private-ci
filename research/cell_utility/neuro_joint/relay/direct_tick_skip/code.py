"""Variable-length commands in each reliable worker stream."""
from ..direct_repeated.study import check


POLL,PLAIN,REPORT = range(3)
DRAIN,TERMINATE = bytes([250]),bytes([251])


def encode(previous,index,kind):
    check(-1<=previous<=index<152 and index>=0 and kind in (POLL,PLAIN,REPORT),"command")
    gap = index-previous
    check(gap or kind!=POLL,"repeat poll")
    return bytes([3*gap+kind]) if gap<70 else bytes([210+kind,index])


def decode(previous,raw):
    check(len(raw) in (1,2) and raw[0]<213,"wire code")
    if raw[0]<210:
        delta,kind = divmod(raw[0],3)
        index = previous+delta
    else:
        check(len(raw)==2,"truncated escape")
        kind,index = raw[0]-210,raw[1]
    check(encode(previous,index,kind)==raw,"noncanonical")
    return index,kind
