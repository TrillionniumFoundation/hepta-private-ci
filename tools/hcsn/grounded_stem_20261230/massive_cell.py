"""All four locales use one 60-dimensional output subspace, no fetched sentences required."""
from hashlib import sha256
from pathlib import Path
import re, unicodedata as ud, json, sys, time, os
import numpy as np
from . import intent_cell as c, role_intent as legacy, physical_actions as act
from .scale_replay import require
from .scale_visit_dense import dense_history

HERE=Path(__file__).resolve().parent
LANG=("en","zh","es","fr")
COUNTS=(230,253,228,235)
ORDER=["datetime_query","iot_hue_lightchange","transport_ticket","takeaway_query","qa_stock","general_greet","recommendation_events","music_dislikeness","iot_wemo_off","cooking_recipe","qa_currency","transport_traffic","general_quirky","weather_query","audio_volume_up","email_addcontact","takeaway_order","email_querycontact","iot_hue_lightup","recommendation_locations","play_audiobook","lists_createoradd","news_query","alarm_query","iot_wemo_on","general_joke","qa_definition","social_query","music_settings","audio_volume_other","calendar_remove","iot_hue_lightdim","calendar_query","email_sendemail","iot_cleaning","audio_volume_down","play_radio","cooking_query","datetime_convert","qa_maths","iot_hue_lightoff","iot_hue_lighton","transport_query","music_likeness","email_query","play_music","audio_volume_mute","social_post","alarm_set","qa_factoid","calendar_set","play_game","alarm_remove","lists_remove","transport_taxi","recommendation_movies","iot_coffee","music_query","play_podcasts","lists_query"]
SCALES=("0.1B","0.5B","1B")


def content():
    features=[]
    associations=[]
    for lang,size in zip(LANG,COUNTS,strict=True):
        a=(HERE/f"massive_{lang}.txt").read_text(encoding="utf8").splitlines()
        require([line.split()[0] for line in a]==ORDER,"label drift")
        start=len(features)
        for j,line in enumerate(a):
            parts=re.split(r" (?=-?\d+@)",line.split(" ",1)[1])
            for part in parts:
                number,alternatives=part.split("@")
                require(0<abs(int(number))<=12,"coefficient range")
                for term in alternatives.split("|"):
                    require(all(re.fullmatch(r"[\u3400-\u9fff]+" if lang=="zh" else
                                             r"[a-z0-9]+(?: [a-z0-9]+)*\*?",x) for x in term.split("&")),
                            "malformed term")
                    features.append((lang,term))
                    associations.append((j,int(number)))
        require(len(features)-start==size,"incomplete locale")
    require(len(features)==len(set(features))==946,"ambiguous event")
    w=np.zeros((len(features),60),dtype=np.int64)
    for i,(j,v) in enumerate(associations):
        w[i,j]=v
    return features,w


def normalize(lang,text):
    require(type(text)==str and lang in LANG,"text and locale")
    text=ud.normalize("NFKC",text).lower()
    if lang=="zh":
        return "".join(c for c in text if not c.isspace())
    text="".join(t for t in ud.normalize("NFD",text) if not ud.combining(t))
    return " "+" ".join(re.findall("[a-z0-9]+",text))+" "


class Matcher:
    def __init__(self,features):
        self.rules={lang:[] for lang in LANG}
        self.short=set()
        for i,(lang,v) in enumerate(features):
            terms=v.split("&")
            if len(terms)==1 and (len(v)<=2 if lang=="zh" else " " not in v):
                self.short.add(i)
            if lang!="zh":
                terms=[" "+(x[:-1] if x.endswith("*") else x+" ") for x in terms]
            self.rules[lang].append((i,terms))
    def active(self,lang,text):
        u=normalize(lang,text)
        return [i for i,v in self.rules[lang] if all(x in u for x in v)]


def codes(n):
    require(type(n)==int and 0<n<=2048,"11-bit capacity")
    x=(np.arange(32)[:,None]>>np.arange(5))&1
    basis=np.column_stack((np.ones(32,dtype=int),x,x[:,:1]*x[:,1:],x[:,1]*x[:,2]))
    bits=(np.arange(n)[:,None]>>np.arange(11))&1
    out=(1.-2.*((bits@basis.T)&1))/np.sqrt(32.)
    require(np.array_equal(out[:min(n,1017)],c.codes(min(n,1017))),"legacy address changed")
    return out


def tables(scale):
    _,w=content()
    before=0 if scale=="0.1B" else 1017
    offset=0 if not before else 150
    require(scale in SCALES,"scale")
    base=np.zeros((before+len(w),offset+60),dtype=np.int64)
    if before:
        base[:before,:offset]=legacy.construct()[2]["original"]
    multi=base.copy()
    multi[before:,offset:]=w
    return base,multi,before,offset


class Bank:
    def __init__(self,root,scale,t):
        self.prog=c.r.program_for(scale)
        self.w,self.heads,self.cfg,info=act.build(root,json.loads((HERE/"scale_results.json").read_bytes()),scale)
        prev=json.loads((HERE/"physical_ui_results.json").read_bytes())["scales"][scale]
        self.origin=info["template_sha256"]
        require(self.origin==prev["template_sha256"],"scale-specific parent")
        self.ref=self.actions()
        x=codes(len(t))
        self.x=x.astype("<f4")
        self.out=slice(-t.shape[1]-act.J,-act.J)
        self.inp=slice(act.J,act.J+len(t))
        require(len(t)+act.J<=self.cfg.width and t.shape[1]+act.J<=self.cfg.width,"capacity")
        p=self.w["input_projection.weight"].astype(float)
        self.initial=self.x@p[self.out].T
        inverse=np.sqrt(1/64+self.cfg.rms_eps)*np.linalg.solve(p.T@p,p.T)
        coef=x@inverse
        self.changed=0
        def put(w,k,y):
            self.changed+=int(np.count_nonzero(w[k]!=np.asarray(y,dtype=w.dtype)))
            w[k]=y
        for name,slope,bias in (("gate",48.,-36.),("drive",.55,0.),("time",0.,0.)):
            path=f"blocks.0.{name}."
            put(self.w[path+"weight"],self.inp,coef*slope if slope else 0.)
            put(self.w[path+"bias"],self.inp,bias)
        for layer in range(self.cfg.layers):
            path=f"blocks.{layer}.out."
            put(self.w[path+"weight"],self.out,0.)
            require(not self.w[path+"bias"][self.out].any(),"offset")
        b=c.s.af.response(np.array([[.55]]))[0,0]
        self.unit=self.cfg.effective_residual_scale*6*(b-.375)*c.r.sigmoid(12.)
        self.writable=self.w["blocks.0.out.weight"][self.out,self.inp].T
        require(not self.writable.any(),"blank")
        self.writable[:]=t
        self.base=self.digest()

    def actions(self):
        scores,receipt=act.forward(self.w,self.heads,self.cfg,c.s.act_inputs())
        require(receipt["mismatch"]==0 and len(scores)==129,"ACT")
        return dict(count=len(scores),raw=receipt["output_sha256"],integer=c.fingerprint(list(scores.values())))

    def digest(self):
        return act.digest(self.w,self.prog)

    def decode(self,idx):
        y=self.x[idx]
        h=dense_history(self.w,self.cfg,y[:,None])[:,0]
        raw=(h[:,self.out].astype(float)-self.initial[idx])/self.unit
        out=np.rint(raw).astype(np.int64)
        error=float(abs(out-raw).max())
        require(error<.25 and np.array_equal(out,self.writable[idx]),"physical read failed")
        return out,error

    def sweep(self,chunk=128):
        rows=[]
        worst=0.
        for start in range(0,len(self.x),chunk):
            values,error=self.decode(slice(start,start+chunk))
            rows.append(values)
            worst=max(error,worst)
        return np.vstack(rows),worst


def run(root,scale):
    start=time.monotonic()
    base,t,n,k=tables(scale)
    m=Bank(root,scale,base)
    print("loaded",scale,time.monotonic()-start,flush=True,file=sys.stderr)
    # The complete decoded cross-block table is checked in the edited state.
    # Before, after undo and after replay, also read one distinct event per locale and older bank.
    probes=[n+int(sum(COUNTS[:j])) for j in range(4)]+([0,500,1016] if n else [])
    raw,e0=m.decode(probes)
    require(np.array_equal(raw,base[probes]),"old probe")
    try:
        m.writable[n:,k:]=t[n:,k:]
        installed=m.digest()
        require(installed!=m.base,"write absent")
        full,err=m.sweep()
        require(np.array_equal(full,t) and m.actions()==m.ref,"full output or action")
        zero=int(np.count_nonzero(full[:n,k:])+np.count_nonzero(full[n:,:k]))
        require(zero==0,"overlap")
        m.writable[n:,k:]=0
        undone=m.digest()
        old,e1=m.decode(probes)
        require(undone==m.base and np.array_equal(old,raw),"undo")
        m.writable[n:,k:]=t[n:,k:]
        replay=m.digest()
        again,e2=m.decode(probes)
        require(replay==installed and np.array_equal(again,t[probes]) and m.actions()==m.ref,"replay")
    except BaseException:
        m.writable[:]=base
        raise
    print("done",scale,time.monotonic()-start,flush=True,file=sys.stderr)
    return dict(scale=scale,width=m.cfg.width,layers=m.cfg.layers,template=m.origin,structure=m.changed,
                origin=m.base,edited=installed,restored=undone,replayed=replay,actions=m.ref,
                positions=int(t.size),new=int(np.count_nonzero(t!=base)),events=len(t),
                retained=int(np.count_nonzero(base)),cross_nonzero=zero,cross_positions=k*946+n*60,
                full=c.fingerprint(full),prior=c.fingerprint(full[:n,:k]) if n else None,
                block=c.fingerprint(full[n:,k:]),max_error=err,check_errors=[e0,e1,e2],
                probe_ids=probes),full[n:,k:].copy()


if __name__=="__main__":
    folder=Path(sys.argv[3])
    folder.mkdir(exist_ok=True)
    report,block=run(Path(sys.argv[1]),sys.argv[2])
    with (folder/(sys.argv[2]+".npy")).open("xb") as f:
        np.save(f,block,allow_pickle=False)
    with (folder/(sys.argv[2]+".json")).open("x") as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write("\n")
    print(json.dumps(report,sort_keys=True))
