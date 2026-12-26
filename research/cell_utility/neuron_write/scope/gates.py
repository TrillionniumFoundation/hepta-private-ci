"""No evaluation labels, grouping indices, protected answers or original targets at query time."""
from .registry import mask,MARK,occurrences,words

MODES = ("exact","subject","strict","member","overlap")


class Gates:
    def __init__(self,cases,table):
        self.names = [words(c.subject) for c in cases]
        self.literal = [words(c.text) for c in cases]
        self.registered = [table.get(mask(c.template),frozenset()) for c in cases]
        self.relation = [c.relation for c in cases]
        self.map = table
        self.lengths = sorted({len(s) for s in table},reverse=True)

    def relations(self,seq):
        for n in self.lengths:
            if n<=len(seq) and seq[-n:] in self.map:
                return self.map[seq[-n:]]
        return frozenset()

    def predict(self,text):
        x = words(text)
        out = dict.fromkeys(MODES,-1)
        exact = [j for j,t in enumerate(self.literal) if x==t]
        if exact:
            return dict.fromkeys(MODES,exact[0]) if len(exact)==1 else out
        found = [(j,i) for j,s in enumerate(self.names) for i in occurrences(x,s)]
        if len(found)!=1:
            return out
        j,i = found[0]
        out["subject"] = j
        y = x[:i]+(MARK,)+x[i+len(self.names[j]):]
        group = self.relations(y)
        if self.relation[j] in group:
            out["member"] = j
            if len(group)==1:
                out["strict"] = j
        if group & self.registered[j]:
            out["overlap"] = j
        return out
