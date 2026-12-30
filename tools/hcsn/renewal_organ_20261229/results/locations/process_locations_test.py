from process_locations import LocationField,candidates,predict,STAGES,SCOPES
def frame(n,*ss):
    return dict(participants=n,sentence_texts=ss)
def values(f,idx=0,tick=1,stage='morph'):
    return {p.value for p in f.ranked(idx,tick,'prefix',stage)}
a=frame(['parcel'],'The parcel is on the shelf.','A bell rings.','A bell rings.','A bell rings.')
assert predict(a)[0]==['-','shelf','shelf','shelf','-']
assert predict(dict(a,states='never read',answer='drawer'))==predict(a)
b=frame(['boxes','locker'],'The boxes are in the front of the lockers.')
v=LocationField(b)
assert {'locker','lockers','front of the lockers','front of locker'}<=values(v)
assert 'front of the lockers'not in values(v,stage='join')
c=frame(['ball'],'A ball rests in a basket and a tray.')
v=LocationField(c)
assert {'basket','tray','basket and tray','basket and a tray'}<=values(v)
d=frame(['key','chest'],'A chest contains a key.','It moves into a drawer.')
assert 'chest'in values(LocationField(d))
e=frame(['card'],'A card is in the drawers.','It moved to the shelf.')
assert candidates(e,0,1)[0].value=='drawer'
assert predict(e)[0][-1]=='shelf'
assert 'shelf'not in values(LocationField(e))
f=frame(['coin'],'The coin is on the desk.','The coin disappears.')
assert predict(f)[0][-1]=='-'
negative=[
    frame(['cup'],'The cup is not on the table.'),
    frame(['book'],'A book is in the boxes.'),
    frame(['card'],'The card rests in the front of the red drawer.'),
    frame(['paint'],'The paint is on a wall and a floor.'),
    frame(['bead'],'The bead is inside the small blue box.')
]
def run():
    for r in [a,b,c,d,e,f,*negative]:
        fld=LocationField(r)
        for t in range(1,fld.T+1):
            s=LocationField(frame(r['participants'],*r['sentence_texts'][:t]))
            for j in range(fld.P):
                assert fld.ranked(j,t)==s.ranked(j,t)
                assert fld.predict()[j][:t+1]==s.predict()[j]
                for scope in SCOPES:
                    prev=set()
                    for level in STAGES:
                        v=fld.ranked(j,t,scope,level);words={q.value for q in v}
                        assert prev<=words and len(words)==len(v)
                        prev=words
    return [predict(v)[0][-1]for v in negative]
if __name__=='__main__':print(run())