"""Historical analysis only. Never selects task files or modifies live weights."""
import argparse
import json
from math import fsum,sqrt,sumprod
from pathlib import Path

from trial import BASE, H, OLD, TAGS, Context, check, clip, direction, dump, mean, metadata, panel, raw, row_score, sha, squash
from protection import Shield, orthogonal
from source import bound, features, records, snapshot


def effect(rows):
    q,p,y = list(zip(*(r[:3] for r in rows)))
    old = mean([(v-t)**2 for v,t in zip(q,y)])
    new = mean([(v-t)**2 for v,t in zip(p,y)])
    cross = mean([2*(a-t)*(b-a) for a,b,t in zip(q,p,y)])
    square = mean([(b-a)**2 for a,b in zip(q,p)])
    parts = [mean([r[3][i]*(r[0]+r[1]-2*r[2]) for r in rows])
             for i in range(len(rows[0][3]))]
    check(abs(new-old-cross-square)<1e-12 and abs(new-old-fsum(parts))<1e-12,"decomposition")
    return dict(old=old,new=new,delta=new-old,cross=cross,square=square,
                oracle=-cross/(2*square) if square else None,attribution=parts,
                worse=sum((a-t)**2<(b-t)**2 for a,b,t in zip(q,p,y)))


def split(a,b,changes):
    u = (clip(b)-clip(a))/(b-a) if b!=a else 0.
    values = [u*x for x in changes]
    check(abs(fsum(values)-clip(b)+clip(a))<1e-12,"clipped sum")
    return values


def orthogonal_baseline(rows,w):
    mat = [[1.]*12+[0.]*24]+[f for f,z,y,p,nominal in rows]
    targets = [1.]+[p-.5 for f,z,y,p,nominal in rows]
    basis,_ = orthogonal(mat)
    fitted = list(w)
    for i,(r,t) in enumerate(zip(mat,targets)):
        x = (t-sumprod(fitted,r))/sumprod(basis[i],r)
        fitted = [a+x*b for a,b in zip(fitted,basis[i])]
    check(max(abs(t-sumprod(fitted,r)) for r,t in zip(mat,targets))<1e-12,"linear anchors")
    return fitted


def historical(args,meta,cp):
    stream = records(args.energy,args.old,meta)
    groups = [[] for _ in H]
    hist = [[] for _ in H]
    for j in range(628):
        _,obs = next(stream)
        _,ys = next(stream)
        for k,(r,y) in enumerate(zip(obs,ys)):
            if j%32!=31:
                hist[k].append((r,y))
            else:
                w = snapshot(hist[k],r)[0]
                groups[k].append((features(r),direction(r[81:93],r[24:40]),y,r[111],w))
    check(next(stream,None) is None,"historical tail")
    analyses = {}
    controls = {}
    for tag,model in zip(TAGS,cp["models"]):
        out = []
        controls[tag] = []
        for k,(m,rows) in enumerate(zip(model,groups)):
            cases = []
            for f,z,y,orig,w in rows:
                u,v = row_score(w,f),row_score(m,f)
                d = [(b-a)*c for a,b,c in zip(w,m,f)]
                parts = [fsum(d[a:b]) for a,b in ((0,12),(12,20),(20,28),(28,36))]
                cases.append((orig,clip(v),y,[clip(u)-orig,*split(u,v,parts)]))
            e = effect(cases)
            e["first_eight"] = effect(cases[:8])
            e["last_eleven"] = effect(cases[8:])
            controls[tag].append(orthogonal_baseline(rows,m))
            s = Shield([(f,z,p) for f,z,y,p,w in rows])
            from protection import ROW
            row = ROW.unpack(s.pack(m,[0.]*20))
            e["max_anchor_error"] = s.check(row)
            e["t_norm"] = sqrt(sumprod(row[56:],row[56:]))
            # Post-hoc check on other old rows. Most have contributed to at least one checkpoint.
            old,changed,wide,active = [],[],[],0
            for r,y in hist[k]:
                f = features(r)
                q = clip(row_score(m,f))
                z = direction(r[81:93],r[24:40])
                basis = s.features(f)
                p = s.read(row,f,z,basis)
                wide.append((s.untapered(row,f,z,basis)-y)**2)
                active += int(s.taper(f[20:])>0.)
                old.append((q-y)**2)
                changed.append((p-y)**2)
            e["nonanchor"] = [mean(old),mean(wide),mean(changed)]
            e["nonanchor_active"] = active
            e["support_radius"] = sqrt(s.r2)
            out.append(e)
        analyses[tag] = out
    return analyses,controls


def simple(rows,reference,adaptive):
    budget,n,d = 0.,1/2048,1/1024
    losses = []
    for j,(q,p,y,parts,frozen,protected,projected,*_) in enumerate(rows):
        a = q if reference=="I0" else frozen
        v = p-a
        k = a if v>=0 else 1.-a
        bound = budget/(sqrt(k*k+budget)+k)
        gain = min(1.,max(0.,n/d)) if adaptive else 1.
        if v:
            gain = min(gain,bound/abs(v))
        pred = a if j%32==31 else a+v*gain
        loss = (pred-y)**2
        losses.append(loss)
        if j%32!=31:
            n += v*(y-a)
            d += v*v
            budget += 1.02*(a-y)**2-loss
            check(budget>=-1e-12,"simple budget")
            budget = max(0.,budget)
    return mean(losses)


def future(args,name,meta,cp,controls,reference):
    src = bound(args.future/(name+".csv"),meta).splitlines()
    data = [float(r.split(b",")[1]) for r in src[1:15863]]
    sig = [(x+y)/2 for x,y in zip(data[::2],data[1::2])]
    old = raw(args.private/(name+".sealed"),5000000).splitlines()
    check(len(old)==156,"development length")
    agents = panel(cp["rules"])
    output = {}
    for tag,model in zip(TAGS,cp["models"]):
        result = []
        for k,h in enumerate(H):
            ctx = Context()
            rows = []
            for j,packet in enumerate(old):
                mu,s,p,probes,_,issued,_,_ = json.loads(packet)[4]
                x = [p[key][k] for key in BASE]
                credit = sumprod(model[k][:12],x)
                side = ctx.observe(x,credit)
                f = [v-.5 for v in x]+side+[0.]*16
                z = direction(x,side)
                b = row_score(model[k],f)
                linear = clip(row_score(controls[tag][k],f))
                arm = [agents[tag+"."+key][k] for key in ("I0","I1")]
                u,v = [a.issue(j,b,z) for a in arm]
                check(u==probes[tag+".I0"][k] and v==probes[tag+".I1"][k],"unchanged old predictions")
                delta = [(r-l)*b1 for l,r,b1 in zip(arm[0].w,arm[1].w,z)]
                parts = split(u[0],v[0],[fsum(delta[:12]),fsum(delta[12:])])
                y = squash(sig[4032+j*25+h-1],mu,s)
                rows.append((clip(u[0]),clip(v[0]),y,parts,clip(b),issued[tag+".I1"][k],linear,
                             arm[0].gain,arm[1].gain))
                for a in arm:
                    a.settle(j,y,j%32==31)
                ctx.err = 0. if j%32==31 else y-credit
            e = effect(rows)
            e["first32"] = effect(rows[:32])
            e["later"] = effect(rows[32:])
            e["average_gains"] = [[mean(col) for col in zip(*(r[i] for r in rows))] for i in (7,8)]
            e["controls"] = {ref+"_"+mode:simple(rows,ref,mode=="positive")
                             for ref in ("I0","frozen") for mode in ("hard","positive")}
            e["controls"].update({key:mean([(r[i]-r[2])**2 for r in rows])
                                  for key,i in (("frozen",4),("signed",5),("linear",6))})
            for arm,v in (("I0",e["old"]),("I1",e["new"]),("frozen",e["controls"]["frozen"])):
                check(abs(v-reference["scores"][tag+"."+arm]["full"][k])<1e-15,"published score")
            result.append(e)
        output[tag] = result
    return output


def main():
    cli = argparse.ArgumentParser()
    for opt in ("old","energy","future","private"):
        cli.add_argument("--"+opt,type=Path,required=True)
    args = cli.parse_args()
    meta = metadata(OLD)
    release = json.loads(raw(OLD/"RESULT.json",150000))
    saved = raw(args.private/"exchange.json",40000)
    check(sha(saved)==release["checkpoint_sha256"],"fixed checkpoint")
    cp = json.loads(saved)
    history,controls = historical(args,meta,cp)
    tests = {key:future(args,key,v,cp,controls,release["tasks"][key])
             for key,v in meta["tasks"].items()}
    print(dump(dict(anchors=history,development=tests)).decode(),end="")


if __name__=="__main__":
    main()
