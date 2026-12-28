"""Source block five. Same public text archive, encoder, calibration and split order."""
from base64 import b64encode
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import sys
import zlib

from massive_capture import PANEL,TEXT,N,TOTAL
from massive_data import PIECE,ROOT,checked,unpack
from massive_encoder import VERSION,load
from massive_fourth import fourth
from massive_graph import EPIN
from massive_panel import ARCHIVE,LANG,body,digest,order,read,require,tidy,views
from massive_second import second,encode,project
from massive_third import selection as third

V="3acffd12676f8a90230e1f0f5fbc288903d57c47156819fe789133000f870265"
T="4435b35e877f056168c54bdcd41535dbacb23593ed129f1dc3d07e778e0d5f1a"
F="415c2709d141cde15dc4fd17b740a7de41514c7ba9c023462970dfe125fa5edb"


def select(docs,catalog,earlier,used):
    groups=defaultdict(list)
    for k,(split,_,action,_) in docs[LANG[0]].items():
        if split=="test":
            groups[catalog["actions"].index(action)].append(k)
    fresh=[]
    for label in range(60):
        fresh.extend((k,label) for k in sorted(groups[label],key=order)[16:24])
    fresh.sort(key=lambda row:order(row[0]))
    keys={int(row[0]) for row in fresh}
    require(bool(keys) and len(keys)==len(fresh) and keys.isdisjoint(used),"new source IDs")
    words=[]
    for k,j in fresh:
        for lang in LANG:
            p,d,y,w=docs[lang][k]
            require(p=="test" and y==catalog["actions"][j] and
                    d==catalog["domains"][catalog["owners"][j]],"parallel assignment")
            words.append(w)
    raw=set(earlier)
    normalized=set(map(tidy,earlier))
    return dict(selection=[[int(k),j] for k,j in fresh],count=len(words),text=digest(words),
                exact="".join(str(int(w in raw)) for w in words),
                normalized="".join(str(int(tidy(w) in normalized)) for w in words)),words


def sample(path):
    docs=read(path/ARCHIVE)
    catalog,old=views(docs)
    require(sha256(body(catalog)+b"\n").hexdigest()==PANEL and
            sha256(body(old)+b"\n").hexdigest()==TEXT,"fixed starting panel")
    used={n for split in catalog["ids"].values() for n,_ in split}
    v,words,names=second(docs,catalog,old)
    require(v==checked(ROOT/"massive_v.json",V)["second"],"second")
    earlier=old+words
    used.update(i for i,_ in v["selection"])
    for loader,key,pin,label in ((third,"t",T,"third"),(fourth,"f",F,"fourth")):
        description,words=loader(docs,catalog,earlier,used)
        require(description==checked(ROOT/f"massive_{key}.json",pin)[label],"history")
        earlier.extend(words)
        used.update(i for i,_ in description["selection"])
    description,words=select(docs,catalog,earlier,used)
    print("new",description["count"],description["exact"].count("1"),
          description["normalized"].count("1"),digest(description),flush=True)
    return description,(old[:N],names,words)


def write(out,x,doc,versions,profiles):
    require(x.shape==(doc["count"],63) and x.dtype.str=="|i1","bytes")
    raw=x.tobytes()
    stored=zlib.compress(raw,9)
    stream=dict(file="massive_g_features.z",stored_bytes=len(stored),shape=list(x.shape),
                stored_sha256=sha256(stored).hexdigest(),unpacked_sha256=sha256(raw).hexdigest())
    meta=dict(key="g",panel=PANEL,prior=[V,T,F],source=VERSION,versions=versions,profile=profiles,
              fifth=doc,streams=dict(features=stream))
    out.mkdir()
    entries={}
    for i in range(0,len(stored),PIECE):
        chunk=stored[i:i+PIECE]
        entries["massive_g_features_%02d.json"%(i//PIECE)]=[i,sha256(chunk).hexdigest(),
                                                          b64encode(chunk).decode("ascii")]
    entries["massive_g.json"]=meta
    for name,record in entries.items():
        content=body(record)+b"\n"
        with (out/name).open("xb") as f:
            f.write(content)
        print(name,len(content),sha256(content).hexdigest(),flush=True)
    require(unpack(out,"massive_g_features",stream,x.shape,"i1",True).tobytes()==raw,"reread")


def run(path,folder,out):
    desc,texts=sample(path)
    network,tok,versions=load(folder)
    print("versions",versions,flush=True)
    rows=[]
    for phrases in texts:
        rows.append(encode(phrases,tok,network))
        print("encoded",rows[-1][1],flush=True)
    first=checked(ROOT/"massive_e.json",EPIN)
    prior=checked(ROOT/"massive_v.json",V)
    before=unpack(ROOT,"massive_e_features",first["streams"]["features"],(TOTAL,63),"i1",True)
    names=unpack(ROOT,"massive_v_features",prior["streams"]["features"],(2260,63),"i1",True)
    coords=project(rows[0][0],[r[0] for r in rows[1:]],first)
    require(coords[:N].tobytes()==before[:N].tobytes() and
            coords[N:N+60].tobytes()==names[-60:].tobytes(),"unmodified training and menu")
    write(out,coords[N+60:],desc,versions,[r[1] for r in rows])


if __name__=="__main__":
    if len(sys.argv)==2:
        sample(Path(sys.argv[1]))
    elif len(sys.argv)==4:
        run(*map(Path,sys.argv[1:]))
    else:
        raise SystemExit("usage: massive_fifth.py archive_folder [encoder_folder new_output]")
