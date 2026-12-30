from process_place_bounded import MODES,predict
from process_place import predict as original
def sample(p,*ss):
    return dict(participants=p,sentence_texts=ss)
a=sample(['seed','bud'],'The seed is in the tray.','The seed becomes a bud.',
         'It is the next day.')
assert predict(a)[1][-2]=='tray'
assert predict(a,'own')[1][-2]=='?'
assert predict(a)[1][-1]=='-'
assert original(a)[1][-1]=='tray'
b=sample(['bell','clapper'],'The bell is in the hall.','The bell and clapper remain apart.')
assert predict(b)[1][-1]=='hall'
c=sample(['bag','bead'],'A bag contains the bead.','The bead is on the desk.')
assert predict(c)[1][-1]=='desk'
for d in a,b,c:
    for m in MODES:
        for w,v in zip(predict(d,m),original(d,'local')):
            assert len(w)==len(v)
            assert all(y==x or (t and x=='?' and y not in ('?','-'))for t,(x,y)in enumerate(zip(v,w)))
print("bounded synthetic assertions passed")