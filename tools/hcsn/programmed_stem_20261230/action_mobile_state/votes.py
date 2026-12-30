"""Closed label set. Takes the current visible tree, the displayed image and local taps only."""
from pathlib import Path
import re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"action_mobile_read"))
from policy import Controller,W,check,decode

DOMAIN=("birch","cedar","elm","fir","maple","oak","spruce","willow")
check(len({k[0] for k in DOMAIN})==len(DOMAIN),"unique tag required")


def split_view(raw):
    image=None
    keep=[]
    for entry in raw.split("|"):
        if not entry.startswith("P,"):
            keep.append(entry)
            continue
        role,enabled,label,*coords=entry.split(",")
        x,y,r,b=map(int,coords)
        check(image is None and enabled=="1" and label.startswith("Strip ") and
              0<=x<r<=480 and 0<=y<b<=700,"image panel")
        image=label[6:]
    return "|".join(keep),image


def strip(image,name):
    if image is None or len(image)!=272 or image[:136]!=image[136:]:return None,False
    m=re.fullmatch(r"1([01]{7})0(1+)0*",image[:136])
    if not m:return None,False
    return len(m[2]),int(m[1],2)==ord(name[:1].upper()) and name in DOMAIN


def stamps(page,tab,name):
    texts=[n.titles[0] for n in page if n.role=="text"]
    if len(texts)!=4 or texts[0]!=tab+" journal":return None,False
    values=[]
    for title,text in zip(("Start","End"),texts[2:]):
        m=re.fullmatch(title+r" ([0-9]{1,5})",text)
        if m is None:return None,False
        values.append(int(m[1]))
    return values[1]-values[0],texts[1].casefold()=="source "+name


def signature(i,j,left,right,ignore=False):
    (a,u),(b,v)=left,right
    valid=lambda n:type(n) is int and 1<=n<=127
    bits=(a is not None,b is not None,valid(a),valid(b),i!=j,a==b,
          not (ignore or u),not (ignore or v))
    return sum(int(b)<<k for k,b in enumerate(bits))


class Reader(Controller):
    def __init__(self,arm,native):
        super().__init__(arm,native)
        self.panels=[]

    def run(self,q,initial,send):
        def read(cmd):
            raw=send(cmd)
            body,self.image=split_view(raw)
            return body
        self.send=read
        body,self.image=split_view(initial)
        return super().run(q,body,read)

    def journal(self,tab,name):
        pixels=self.image
        live=decode(self.send("READ"))
        if live!=self.visible or pixels!=self.image:return None,False
        buttons=[n for n in live if n.role=="button" and n.titles==("Journal",)]
        if len(buttons)!=1 or not buttons[0].hit:return None,False
        self.tap(self.send,buttons[0])
        pair=stamps(self.visible,tab,name)
        back=[n for n in self.visible if n.hit and n.titles==("Back",)]
        check(len(back)==1,"missing local return")
        self.tap(self.send,back[0])
        check(self.visible==live and self.image==pixels,"changed detail")
        return pair

    def result(self,tab,name):
        t,why=super().result(tab,name)
        if why in ("page","name") or name not in DOMAIN:return None,why
        values=[(t,why=="answer"),strip(self.image,name)]
        self.panels.append(values)
        if self.arm=="legacy":return t,why
        def agree(i,j):
            word=signature(i,j,values[i],values[j],self.arm=="no_id")
            live=self.score(word)>=W["threshold"]
            check(live==(word==63),"vote predicate")
            return live
        joint=agree(0,1)
        if self.arm=="pair" or (self.arm!="strict" and joint):
            return (t,"both") if joint else (None,"conflict")
        values.append(self.journal(tab,name))
        tj=agree(0,2)
        pj=agree(1,2)
        if self.arm=="strict":return (t,"all") if joint and tj and pj else (None,"conflict")
        if tj or pj:return values[2][0],"journal"
        return None,"no_quorum"
