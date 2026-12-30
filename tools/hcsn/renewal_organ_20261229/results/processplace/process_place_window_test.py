from process_place_window import predict
d=dict(participants=['stone','shell'],sentence_texts=['A stone is in the basket.','Another day passes.','The stone and shell rest.'])
assert predict(d,'bounded',2)[1][-1]=='basket'
assert predict(d,'bounded',1)[1][-1]=='?'
assert predict(d,'bounded',0)[1][-1]=='?'
assert predict(d,'own',2)[1][-1]=='?'
a=dict(participants=['box','bead'],sentence_texts=['A box contains a bead.'])
assert predict(a,'bounded',0)[1][-1]=='box'
for n in (-1,4,True,1.0):
    try:predict(a,'own',n)
    except ValueError:continue
    raise AssertionError("invalid window")
print("window assertions passed")