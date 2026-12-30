"""Direct field edits for object/action binding. No optimizer or fitted embeddings."""
from pathlib import Path
import json,sys, re
import numpy as np
from . import peer_editor as p, peer_eval as r, massive_cell as m, massive_eval as e
from .scale_replay import require

HERE=m.HERE
TASKS=("alarm","calendar","lists")
OPS=("insert","delete","query")
INDEX=np.array([[m.ORDER.index(f+"_"+op) for op in (("createoradd" if f=="lists" else "set"),"remove","query")] for f in TASKS])
LEX={
"en":("alarm*|wake me|wake up","calendar*|meeting*|appointment*|event*|agenda","list*|groceries|grocery",
      "set|create|add|schedule|book|put|make|wake me|arrange|remind*|new",
      "delete*|remove*|cancel*|clear|erase|turn off|switch off|disable|forget|cross off|take off",
      "what|which|when|how many|show|read|check|tell me|do i have|is there|are there|whats|what s",
      "not|never|don t|dont|instead|or|except|without|change|move|update|edit|reschedule*"),
"zh":("闹钟|闹铃|叫醒|闹表","日历|会议|日程|约会|行程|会面","清单|列表|购物单",
      "设置|设定|创建|定个|叫醒我|添加|加入|加到|新建|放到|安排一|提醒我|建立|记录",
      "取消|删除|移除|清除|去掉|关闭|关掉|删掉|划掉|清空|关了",
      "什么|几点|多少|哪些|显示|查|有没有|是否有|告诉我|读出|看看|列出|有啥|有哪些",
      "不要|别|不能|不是|或者|还是|除了|修改|更改|推迟|移动|延后|改成"),
"es":("alarma*|despertador*|despierta*","calendario*|reunion*|cita*|evento*|agenda","lista*|compras",
      "pon|poner|ponme|program*|crea*|agreg*|anad*|inclu*|despierta*|nueva|configura*|establece*|apunta*|fija*",
      "elimin*|borr*|quit*|cancel*|suprim*|apag*|desactiva*|saca*|vacia*",
      "que|cuando|cuant*|cual*|muestra*|dime|lee|tengo|hay|revisa*|ensenam*",
      "no|sin|o|excepto|cambia*|modifica*|mueve*|pospon*|reprogram*"),
"fr":("alarme*|reveil*","calendrier*|rendez vous|agenda|reunion*|evenement*","liste*|courses",
      "mets|mettre|ajout*|cre*|programme*|regle*|fixe*|planifi*|organis*|reveille*|inscri*|nouvell*|defini*",
      "efface*|supprim*|annul*|desactiv*|etein*|enlev*|retir*|arrete*|vide*",
      "quel*|quand|combien|montre*|dis moi|lis|est ce|verifi*|affich*|y a t il",
      "ne|pas|sauf|sans|ou|change*|modifie*|deplace*|reporte*|reprogram*")}


def match(lang,text):
    u=m.normalize(lang,text)
    def any_hit(phrases):
        for term in phrases.split("|"):
            key=term if lang=="zh" else " "+(term[:-1] if term.endswith("*") else term+" ")
            if key in u:
                return True
        return False
    flags=[any_hit(item) for item in LEX[lang]]
    obj=flags[:3]
    act=flags[3:6]
    if flags[6] or sum(obj)!=1 or sum(act)!=1:
        return obj,-1
    return obj,m.LANG.index(lang)*9+obj.index(True)*3+act.index(True)


def extra(alpha):
    require(len(alpha)==3 and all(type(x)==int and 0<=x<=12 for x in alpha),"strength")
    data=np.zeros((36,60),dtype=np.int64)
    for h in range(36):
        f,j=h//3%3,h%3
        data[h,INDEX[f]]=-(alpha[j]//2)
        data[h,INDEX[f,j]]=alpha[j]
    return data


def source(path,read,w):
    ids,rows,y=p.corpus(path,read)
    mask=np.zeros((len(ids),3),bool)
    event=np.full((len(ids),4),-1,dtype=int)
    for j,k in enumerate(m.LANG):
        idx,texts,_,_=read(path,k)
        require(idx==ids,"id")
        for i,s in enumerate(texts):
            flags,key=match(k,s)
            mask[i]|=flags
            event[i,j]=key
    z,base,hints=p.signals(rows,w)
    return dict(ids=ids,rows=rows,z=z,base=base,hints=hints,event=event.ravel(),mask=mask),y


def panel(d,operation,teacher,keep):
    event=d["event"]
    idx=np.flatnonzero((event>=0)&(event%3==operation)&keep)
    ref=teacher[idx]
    proposal=[]
    for x in range(13):
        z=d["z"][idx]+extra([x]*3)[event[idx]]
        pred=p.choose(z)
        good=int(((pred==ref)&(ref>=0)).sum())
        wrong=int(((pred!=ref)&(pred>=0)&(ref>=0)).sum())
        unknown=int(((pred>=0)&(ref<0)).sum())
        proposal.append([good-6*wrong,wrong,unknown,good])
    return np.array(proposal,dtype=int)


def options(a):
    return np.flatnonzero((a[:,0]>a[0,0])&(a[:,1]<=a[0,1])&(a[:,2]<=a[0,2])).tolist()


def select(training,audit,loose):
    first=options(training)
    nominee=min(first,key=lambda x:(-training[x,0],training[x,1],x)) if first else 0
    accepted=nominee if loose or nominee in options(audit) else 0
    return dict(suggest=nominee,use=accepted,proposal=training.tolist(),audit=audit.tolist())


def fit(ds,hints,keeps,loose=False):
    log=[]
    for j in range(3):
        scores=[panel(d,j,h,u) for d,h,u in zip(ds,hints,keeps,strict=True)]
        log.append(select(*scores,loose))
    return dict(alpha=[x["use"] for x in log],log=log,
                groups=[int(k.sum())//4 for k in keeps])


def choices(ds,truth):
    full=[np.ones(len(d["base"]),bool) for d in ds]
    hints=[d["hints"] for d in ds]
    shift=[np.roll(a,4) for a in hints]
    out={"parent":dict(alpha=[0]*3),"hand":dict(alpha=[6]*3),"strong":dict(alpha=[12]*3),
         "main":fit(ds,hints,full),"loose":fit(ds,hints,full,True),
         "rotated":fit(ds,shift,full),"feedback":fit(ds,truth,full)}
    for j,task in enumerate(TASKS):
        keep=[~np.repeat(d["mask"][:,j]|np.isin(y[::4],INDEX[j]),4)
              for d,y in zip(ds,truth,strict=True)]
        for d,k in zip(ds,keep,strict=True):
            v=d["event"][k]
            require(not ((v>=0)&(v//3%3==j)).any(),"left-out trigger")
        out[task]=fit(ds,hints,keep)
    return out


def tensor(parent,alpha):
    return np.vstack([parent,extra(alpha)])


def physical(path,parent,profile):
    blank=np.zeros((982,60),np.int64)
    model=m.Bank(path,"0.1B",blank)
    alpha=[0]*3
    model.writable[:]=tensor(parent,alpha)
    first=model.digest()
    old,err=model.sweep()
    require(np.array_equal(old,tensor(parent,alpha)) and model.actions()==model.ref,"expanded parent")
    base=first
    log=[]
    for j,v in enumerate(profile):
        before=tensor(parent,alpha)
        alpha[j]=v
        after=tensor(parent,alpha)
        count=int(np.count_nonzero(before!=after))
        require(count==(0 if v==0 else 12 if v==1 else 36),"changed extent")
        model.writable[946+j::3]=after[946+j::3]
        try:
            observed,error=model.sweep()
            child=model.digest()
            require((base!=child)==bool(v) and np.array_equal(observed,after)
                and model.actions()==model.ref,"forward")
            model.writable[946+j::3]=before[946+j::3]
            restored=model.digest()
            block=range(946+j,982,3)
            back,e1=model.decode(list(block))
            require(restored==base and np.array_equal(back,before[list(block)]),"undo")
            model.writable[946+j::3]=after[946+j::3]
            again,e2=model.decode(list(block))
            replay=model.digest()
            require(child==replay and np.array_equal(again,after[list(block)]),"replay")
        except BaseException:
            model.writable[:]=before
            raise
        log.append(dict(operation=OPS[j],prefix=list(alpha),changed=count,before=base,after=child,back=restored,
                    replay=replay,logical=m.c.fingerprint(observed),max_error=max(error,e1,e2),act=model.ref))
        base=child
    model.writable[:]=old
    require(model.digest()==first,"reset parent")
    return dict(origin=first,parent_table=m.c.fingerprint(old),initial_error=err,steps=log)


def plan(dev,audit,folder,weights,vm):
    require(e.lock(vm)==json.loads((HERE/"peer_plan.json").read_bytes())["source_lock"],"ancestor")
    w=e.physical(folder)
    ds,labels=zip(source(dev,e.inputs,w),source(audit,r.inputs,w),strict=True)
    require(set(ds[0]["ids"]).isdisjoint(ds[1]["ids"]),"split")
    cfg=choices(ds,[p.gold(y) for y in labels])
    print({k:g["alpha"] for k,g in cfg.items()},file=sys.stderr,flush=True)
    run=physical(weights,w,cfg["main"]["alpha"])
    return dict(settings=cfg,writes=run,physical_arm="main",production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(plan(*(Path(q) for q in sys.argv[1:])),sort_keys=True))
