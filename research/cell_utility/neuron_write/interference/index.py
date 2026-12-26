"""Exact sparse lookup. Caller decides which banks may be searched."""
from collections import defaultdict
from ..context.boundary import TAIL
from ..context.route import accept,select
from ..scope.registry import MARK,words


class Index:
    def __init__(self,gates):
        self.gates = gates
        self.literals = defaultdict(list)
        self.starts = defaultdict(list)
        for i,g in enumerate(gates):
            if not 0<len(g.names)<=32 or len(g.literal)!=len(g.names):
                raise ValueError("bank width")
            for j,(literal,name) in enumerate(zip(g.literal,g.names,strict=True)):
                if not name:
                    raise ValueError("empty subject")
                self.literals[literal].append((i,j))
                self.starts[name[0]].append((i,j,name))

    def lookup(self,text,caller,allowed=()):
        if type(caller) is not int or not 0<=caller<len(self.gates):
            raise ValueError("caller")
        scope = (caller,*allowed)
        if any(type(i) is not int or not 0<=i<len(self.gates) for i in scope):
            raise ValueError("bank")
        return self.resolve(words(text),set(scope))

    def resolve(self,x,scope):
        literal,seen = {},{}
        for i,j in self.literals.get(x,()):
            if i in scope:
                literal[i] = j if i not in literal else None
        for p,token in enumerate(x):
            for i,j,name in self.starts.get(token,()):
                if i in scope and i not in literal and x[p:p+len(name)]==name:
                    seen[i] = (j,p,len(name)) if i not in seen else None
        candidates = [accept(i*32+j,"literal") for i,j in literal.items() if j is not None]
        for i,hit in seen.items():
            if hit is None:
                continue
            j,p,w = hit
            g = self.gates[i]
            seq = x[:p]+(MARK,)+x[p+w:]
            for n in g.lengths:
                if n<=len(seq) and seq[-n:] in g.map:
                    if g.relation[j] in g.map[seq[-n:]]:
                        if n==len(seq) or seq[-n-1] in TAIL:
                            candidates.append(accept(i*32+j,"complete"))
                    break
        return select(candidates),len(candidates)
