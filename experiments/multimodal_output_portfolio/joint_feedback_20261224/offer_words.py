"""Exact previous text proposal, without the media pipelines or their imports."""
from collections import Counter


def text_options(draft, corpus):
    # Left/right byte transitions, with space as the boundary symbol.
    alphabet = sorted(set(b" abcdefghijklmnopqrstuvwxyz"+b"".join(corpus)))
    unigram = Counter(b"".join(corpus))
    transitions = Counter((a,b) for w in corpus for a,b in zip(b" "+w,w+b" "))
    lexicon = Counter(t for w in corpus for t in w.split())
    def guess(i):
        before = draft[i-1] if i else 32
        after = draft[i+1] if i+1<len(draft) else 32
        def score(b):
            p = (unigram[b]+1)/(sum(unigram.values())+len(alphabet))
            if before != 95:
                p *= (transitions[before,b]+4*p)/p
            if after != 95:
                p *= (transitions[b,after]+.1)/(unigram[b]+2.)
            return p
        return max(alphabet,key=score)
    char = bytes(guess(i) if c==95 else c for i,c in enumerate(draft))
    i, matched, word = 0, 0, bytearray(char)
    for token in draft.split(b" "):
        if 95 in token:
            legal = [w for w in lexicon if len(w)==len(token)
                     and all(a==95 or a==b for a,b in zip(token,w))]
            if legal:
                word[i:i+len(token)] = min(legal,key=lambda w:(-lexicon[w],w))
                matched += token.count(95)
        i += len(token)+1
    confidence = matched/len(draft)
    return (draft,char,bytes(word)), confidence
