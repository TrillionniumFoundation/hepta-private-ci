"""Streaming bounded state for pinned public roleplay examples. No action execution."""
import json
import re
import numpy as np

EXTRA = 12
WORDS = 53
BLOCK = EXTRA+WORDS


def fields(text,vocab):
    if len(vocab)!=WORDS or not isinstance(text,str):
        raise ValueError("public text or vocabulary")
    terms = re.findall("[a-z]+",text.lower())
    tokens = set(terms)
    flags = [len(terms)>=i for i in (1,4,8,16,32,64)]
    flags += [any(c.isdigit() for c in text),"?" in text,"@" in text,"$" in text,
              bool(tokens&{"and","also","plus"}),bool(tokens&{"or","but","however","instead"})]
    return np.array([w in tokens for w in vocab]+flags,dtype=np.uint8)


def memory_rows(messages,vocab):
    first = None
    current = np.zeros(BLOCK,np.uint8)
    ever = current.copy()
    reply = current.copy()
    for i,m in enumerate(messages):
        role = m["role"]
        if role=="user" and not m.get("tool_calls"):
            current = fields(m.get("content") or "",vocab)
            if first is None:
                first = current
            ever |= current
        elif role=="assistant":
            # This is the entire observation at position i. Only after the caller
            # resumes the stream may the current answer update the next state.
            yield i,np.concatenate((current,first if first is not None else current,ever,reply))
            if not m.get("tool_calls") and (m.get("content") or "").strip():
                reply = fields(m["content"],vocab)
        elif role not in ("tool","user"):
            raise ValueError("unexpected role")


def bounded(root,domain,p,bits):
    import prefix
    spec = json.loads((root/"pinned"/"sources.json").read_bytes())
    files = [x for x in spec["objects"] if "_"+domain+"_" in x["name"]]
    if len(files)!=4:
        raise ValueError("source count")
    n = 0
    words = sum(prefix.WIDTHS[:3])
    saved = np.empty((len(p.y),4*BLOCK-WORDS),np.uint8)
    for s,f in enumerate(files):
        data = json.loads(prefix.file_bytes(root/"taudata",f))
        ids = {t["id"] for t in data["tasks"]}
        partition = prefix.partition(domain,ids)
        for e in data["simulations"]:
            if e["reward_info"]["reward"]!=1:
                continue
            g = partition[e["task_id"]][0]
            expected = {i:(q,y) for i,q,y in prefix.project(e,domain)}
            for i,row in memory_rows(e["messages"],prefix.WORDS):
                if i not in expected:
                    continue
                q,y = expected.pop(i)
                if (s,g,e["trial"],y)!=(p.source[n],p.group[n],p.trial[n],p.y[n]):
                    raise ValueError("attempt alignment")
                if not np.array_equal(prefix.encode(q)[1:prefix.BASE],bits[n]):
                    raise ValueError("changed prefix")
                if not np.array_equal(row[:WORDS],bits[n,words:words+WORDS]):
                    raise ValueError("visible vocabulary mismatch")
                saved[n] = row[WORDS:]
                n += 1
            if expected:
                raise ValueError("missing decision")
    if n!=len(p.y):
        raise ValueError("omitted trial")
    return saved
