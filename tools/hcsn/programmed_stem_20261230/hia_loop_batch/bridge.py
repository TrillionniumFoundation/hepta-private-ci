"""Return diagnostic spans only. No authority, clock service or task runtime."""
from functools import lru_cache
from .engine import Batch,MAX_ROWS,require


@lru_cache(maxsize=1)
def default():
    return Batch()


def extract_many(requests):
    kernel = default()
    from loop_action.model import candidates
    from loop_field.bridge import as_spans
    require(type(requests) in (list,tuple) and 1<=len(requests)<=MAX_ROWS,'request count')
    data = [candidates(t,text) for t,text in requests]
    selected = kernel.decode([(n,h) for n,h,pos in data])
    return [as_spans(text,pos,hits) for (_,text),(_,_,pos),hits in
            zip(requests,data,selected,strict=True)]


def extract(task,text):
    return extract_many([(task,text)])[0]
