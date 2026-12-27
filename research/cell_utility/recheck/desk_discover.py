"""Stream only actually reached cards to the peers. The environment owns every target."""
import json
from pathlib import Path
import sys
from .desk_columns import prepare,train,predict,assign,choose
from .desk_columns_lock import encode as policy
from .desk_fit import INDEX
from .desk_languages import paths,load
from .desk_online import ORDERS,shuffled
from .desk_graph import Node,encode,decode,need
from .wide_archive import digest

HERE = Path(__file__).resolve().parent
HEADS = ("7.distinct","7.bp","7.ridge","7.freq","4.ridge")
NETWORKS = ("private","ring","direct")
N = 8


def build(args):
    features,labs,_,g,_,episodes = prepare(args)
    locked = json.loads((HERE/"desk_columns_lock.json").read_bytes())
    lang,_ = load(*args[3:])
    extra = sorted({w for r in lang for w in r[1:]})
    cards = [(c,extra.index(lang[f][1+i]),extra.index(lang[f][1+j])) for f,c,i,j in INDEX]
    stream = []
    for (f,row),(ff,ref) in zip(paths(),episodes,strict=True):
        p = [(cards[j],a) for j,a in row]
        need(f==ff and [((l,r)[c],a) for (c,l,r),a in p]==ref,"projection")
        stream.append((f,p))
    tables = {}
    for key in HEADS:
        mask,mode = key.split(".")
        x = features["m"]
        s = predict(x[60:],train(x[:30],labs[int(mask)],mode))
        need([policy(choose(s)),policy(assign(s,g))]==locked["choices"]["m."+key][:2],"actions")
        tables[key] = s.tolist()
    return tables,g,stream


def reorder(stream,g,order,noise):
    used = [0]*12
    for j in shuffled(order,len(stream)):
        f,row = stream[j]
        if noise and used[f]<(5 if noise in (2,3) else 1):
            (c,l,r),a = row[0]
            other = g[f^1 if noise in (2,3) else (f+1)%12][used[f] if noise==3 else 0]
            observed = (c,l,other) if c==0 else (c,other,r)
            row = [(observed,a)]+row[1:]
        used[f] += 1
        yield j,f,row


def recipients(i,network):
    if network=="private":
        return ()
    if network=="ring":
        return ((i+1)%N,)
    need(network=="direct","topology")
    return tuple(j for j in range(N) if j!=i)


def play(scores,g,stream,order,method,network,noise,factory=Node,inspect=None,send=encode,receive=decode):
    peers = [factory(scores,method) for _ in range(N)]
    ids = list(reorder(stream,g,order,noise))
    catalog = set(map(tuple,g))
    wins = calls = grouped = malformed = useful = 0
    traffic = packets = arrivals = 0
    curves = []
    log = []
    for t in range(len(ids)//N):
        for node,(j,f,row) in zip(peers,ids[t*N:(t+1)*N],strict=True):
            played = []
            for observe,goal in row:
                a,group = node.decide(*observe)
                grouped += int(bool(group))
                malformed += int(bool(group) and group not in catalog)
                played.append(a)
                calls += a!=4
                if a!=goal:
                    break
            else:
                wins += 1
            log.append([j,played])
        # Inbound edges wait until every sender has snapshotted its outbox.
        pending = [node.pop() for node in peers]
        for i,links in enumerate(pending):
            if not links:
                continue
            for j in recipients(i,network):
                frame = send(t,i,j,links)
                traffic += len(frame)
                packets += 1
                arrived = receive(frame,t,i,j)
                arrivals += len(arrived)
                for edge in arrived:
                    useful += int(peers[j].learn(edge,network=="ring"))
        if t+1 in (1,2,4,8,16,32,64,128,256,576):
            curves.append([t+1,wins,calls,grouped,malformed,useful,traffic])
    need(traffic==packets*16+arrivals*2,"wire")
    learned = [sum(node.group(x) in catalog for x in range(60)) for node in peers]
    if inspect is not None:
        inspect(peers)
    if method=="clique":
        need(malformed==0,"cross-group clique")
    return dict(wins=wins,calls=calls,net=100*wins-calls,grouped=grouped,invalid=malformed,
                resolved=learned,pairs=[len(node.edges) for node in peers],
                received=arrivals,useful=useful,bytes=traffic,packets=packets,
                trace=digest(log),curve=curves)


def run(args,small=False):
    models,g,stream = build(args)
    for key,scores in models.items():
        for o in ORDERS[:1] if small else ORDERS:
            for noisy in range(2):
                for network in NETWORKS:
                    for typ in ("component","clique"):
                        k = f"{key}.{o}.{noisy}.{network}.{typ}"
                        yield k,play(scores,g,stream,o,typ,network,noisy)
        if small:
            break


if __name__=="__main__":
    print(json.dumps(dict(run(sys.argv[1:6],"--smoke" in sys.argv)),sort_keys=True,separators=(",",":")))
