"""Synthetic counterexamples. No dataset reads."""
from process_place import predict
def sample(p,*ss):
    return dict(participants=p,sentence_texts=ss)
a=sample(['box','bead'],'The box contains a bead.')
assert predict(a)[1][-1]=='box'
assert predict(a,'memory')[1][-1]=='?'
b=sample(['stone','shell'],'A stone is in the basket.','The stone and shell rest.')
assert predict(b,'memory')[0][-1]=='basket'
assert predict(b)[1][-1]=='basket'
c=sample(['seed','bud'],'The seed is in the tray.','The seed becomes a bud.')
assert predict(c)[1][-1]=='tray'
assert predict(c)[0][-1]=='-'
dup=sample(['box','Box','bead'],'The box contains a bead.')
assert predict(dup)[-1][-1]=='?'
assert predict(dict(a,states='forbidden',id=2))==predict(a)
# Explicit nonentailment: coordinated agents can be in different places.
bad=sample(['bell','clapper'],'The bell is in the hall.','The bell and clapper remain apart.')
assert predict(bad)[1][-1]=='hall' and predict(bad,'memory')[1][-1]=='?'
# The word 'hold' may be abstract. Absence of entailment is preserved.
bad2=sample(['painting','attention'],'The painting holds attention.')
assert predict(bad2)[1][-1]=='painting'
# Nested holders must not erase the literal intermediate holder.
nest=sample(['bag','coin'],'The bag is in a box.','The bag contains a coin.')
assert predict(nest)[1][-1]=='bag'
# Same text, two roles for one surface. Row shape only protects distinct slots.
aliases=sample(['cab;taxi','taxi','bag'],'The taxi contains the bag.')
assert predict(aliases)[2][-1]=='?'
print("synthetic assertions passed")