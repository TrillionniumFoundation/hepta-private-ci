"""Require a complete relation clause in the query before writing a registered entity."""
from ..scope.registry import MARK,words,occurrences
from ..scope.gates import Gates

STOPS = frozenset(".!?;:。！？；：")
TAIL = STOPS | frozenset(")]}>…\"'”’")


class Clause(Gates):
    def classify(self,text):
        picks = self.predict(text)
        j = picks["member"]
        if j<0:
            return -1,"off"
        if picks["exact"]>=0:
            return j,"literal"
        x = words(text)
        i, = occurrences(x,self.names[j])
        seq = x[:i]+(MARK,)+x[i+len(self.names[j]):]
        n = next(n for n in self.lengths if n<=len(seq) and seq[-n:] in self.map)
        prefix = seq[:-n]
        if not prefix:
            return j,"complete"
        p = prefix[-1]
        if p in STOPS:
            return j,"sentence"
        if p in TAIL:
            return j,"quote"
        if p==",":
            return j,"comma"
        return j,"prefix"
