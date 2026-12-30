"""Offline cross-modal proposal. Runtime exemplar memory, no parameter fitting.

All identifiers and labels are confined to fixture assembly and scoring. The
decision engine sees waveform features, card pixels and episode boundaries.
Its output cannot be sent to an external account or device.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import forge
import hia_q38
import organ
import perception
import temporal_extra as extra
import temporal_span as span
import unseen

HERE=Path(__file__).resolve().parent
PROTOCOL="20f63cde28d7cd1091bb0024e4e7959bf843ce24cca6873b034fcdb730c24aa6"
HOLD=10


def check(ok,why):
    if not ok:
        raise ValueError(why)


def arr_sha(x):
    return sha256(np.asarray(x).tobytes(order="C")).hexdigest()


def design():
    # All arrays are generated from numerical constants or a typed truth table.
    hz=np.fft.rfftfreq(256,1/8000)
    lo,hi=np.log1p(60/700),np.log1p(3800/700)
    edges=700*np.expm1(np.linspace(lo,hi,26))
    triangles=[]
    for a,b,c in zip(edges,edges[1:],edges[2:]):
        t=np.maximum(0,np.minimum((hz-a)/(b-a),(c-hz)/(c-b)))
        triangles.append(t/t.sum())
    phase=np.pi/24*np.arange(1,14)[:,None]*(np.arange(24)+.5)
    selector=np.zeros((10,10,11),dtype="u1")
    for i in range(10):
        for j in range(10):
            selector[i,j,i if i==j else HOLD]=1
    return dict(window=np.hamming(200),mel=np.stack(triangles),dct=np.cos(phase)*np.sqrt(2/24),
                delta=np.arange(-2,3,dtype="<f8")/10,scales=np.array([1.,2.,2.]),
                acoustic=np.array([.97,10.**(-32/10),1.e-10,.5,.03]),top=np.int64(7),
                selector=selector,display_dictionary=organ.SEG.astype("u1"))


def load_weights(path):
    expected=design()
    with np.load(path,allow_pickle=False) as z:
        check(set(z.files)==set(expected),"weight keys")
        w={k:z[k] for k in z.files}
    for k,v in expected.items():
        check(v.shape==w[k].shape and v.dtype==w[k].dtype and arr_sha(v)==arr_sha(w[k]),
              "weight identity "+k)
    return w


def acoustic_features(wave,w):
    check(wave.ndim==1 and np.isfinite(wave).all() and len(wave)>=200 and abs(wave).max()<=1,
          "PCM geometry")
    pre,trim,floor,mean_part,_=w["acoustic"]
    frames=np.lib.stride_tricks.sliding_window_view(wave,200)[::80]
    energy=(frames**2).mean(1)
    check(energy.max()>0,"no audio")
    live=np.flatnonzero(energy>=energy.max()*trim)
    y=wave.copy()
    y[1:]-=pre*wave[:-1]
    frames=np.lib.stride_tricks.sliding_window_view(y,200)[::80][live[0]:live[-1]+1]
    power=abs(np.fft.rfft(frames*w["window"],n=256,axis=1))**2
    logmel=np.log(np.maximum(power@w["mel"].T,floor))
    static=logmel@w["dct"].T
    static-=mean_part*static.mean(axis=0,keepdims=True)
    def delta(v):
        z=np.pad(v,((2,2),(0,0)),mode="edge")
        return sum(a*z[i:i+len(v)] for i,a in enumerate(w["delta"]))
    d=delta(static)
    all_features=np.concatenate([s*v for s,v in zip(w["scales"],(static,d,delta(d)))],axis=1)
    return all_features/np.maximum(np.linalg.norm(all_features,axis=1,keepdims=True),1e-12)


def distances(query,bank):
    # Full utterance DTW. The prefix minimum is the exact left-step scan,
    # unrolled across all reference utterances. No fitted template vectors.
    lengths=np.array([len(v) for v in bank])
    n,m,width=len(bank),len(query),int(lengths.max())
    a=np.zeros((n,width,query.shape[1]))
    for i,v in enumerate(bank):
        a[i,:len(v)]=v
    row=np.full((n,width+1),np.inf)
    row[:,0]=0.
    for u in query:
        d=np.maximum(0.,1.-a@u)
        best=np.minimum(row[:,1:]+d,row[:,:-1]+2*d)
        running=np.cumsum(d,axis=1)
        row[:,1:]=running+np.minimum.accumulate(best-running,axis=1)
        row[:,0]=np.inf
    return row[np.arange(n),lengths]/(m+lengths)


def slow_distance(a,b):
    d=np.maximum(0.,1.-a@b.T)
    x=np.full((len(a)+1,len(b)+1),np.inf)
    x[0,0]=0.
    for i in range(len(a)):
        for j in range(len(b)):
            x[i+1,j+1]=min(x[i,j]+2*d[i,j],min(x[i,j+1],x[i+1,j])+d[i,j])
    return x[-1,-1]/(len(a)+len(b))


def image_set(file,blob,prefix,used):
    unseen.check(file,blob)
    table=np.loadtxt(file,delimiter=",",dtype="u1")
    check(table.shape[1]==65 and table[:,:64].max()<=16,"pixel geometry")
    # Only fixture assembly sees row labels. No filtering by model accuracy.
    picks=[]
    for digit in range(10):
        ids=np.flatnonzero(table[:,-1]==digit)
        order=sorted(ids,key=lambda k:sha256((prefix+"/"+str(k)).encode()).digest())
        chosen=[]
        for i in order:
            a=table[i,:64]
            if a.tobytes() not in used:
                used.add(a.tobytes())
                chosen.append(a.reshape(8,8))
            if len(chosen)==12:
                break
        check(len(chosen)==12,"missing images")
        picks.append(np.stack(chosen))
    return np.stack(picks,axis=1)


def audio_set(root,idx,speakers):
    # Only this factory inspects labels. Callers receive no paths.
    buckets={(s,d):[] for s in speakers for d in range(10)}
    fingerprints=set()
    for path,blob in idx["items"]:
        digit,speaker,_=Path(path).stem.split("_")
        wave=extra.read(root/path,blob)
        fingerprints.add(arr_sha(wave))
        buckets[speaker,int(digit)].append(wave)
    check(len(fingerprints)==120 and all(len(v)==2 for v in buckets.values()),"reference layout")
    return [[[buckets[s,d][r] for d in range(10)] for r in range(2)] for s in speakers],fingerprints


def assemble(args):
    ref,test=extra.source_index(),span.index()
    speakers=sorted({Path(k).stem.split("_")[1] for k,_ in ref["items"]})
    check(len(speakers)==6 and test["commit"]==ref["commit"],"cohort definition")
    support,sha_s=audio_set(args.support,ref,speakers)
    query,sha_q=audio_set(args.query,test,speakers)
    check(sha_s.isdisjoint(sha_q),"PCM overlap")
    used=set()
    cards=image_set(args.images/"optdigits.tes",unseen.BLOBS[1],"cross-cards",used)
    targets=image_set(args.images/"optdigits.tra",unseen.BLOBS[0],"cross-targets",used)
    check(len(used)==240,"image overlap")
    rng=np.random.default_rng(20261229)
    board,shifted,pictures=[],[],[]
    enrollment,spoken=[],[]
    test_image_labels,test_voice_labels=[],[]
    for block in range(12):
        speaker,r=divmod(block,2)
        a,b,c=(rng.permutation(10) for _ in range(3))
        board.append(cards[block,a])
        shifted.append(cards[block,(a+1)%10])
        pictures.append(targets[block,b])
        enrollment.append([support[speaker][r][i] for i in a])
        spoken.append([query[speaker][r][i] for i in c])
        test_image_labels.append(b)
        test_voice_labels.append(c)
    # Permute gallery columns before inference. Off-diagonal control is made
    # from the same gallery images by assigning the wrong card to each voice.
    visual=np.stack(board)
    slots={im.tobytes():i for i,im in enumerate(visual.reshape(-1,8,8))}
    mismatch=np.array([slots[im.tobytes()] for im in np.stack(shifted).reshape(-1,8,8)])
    blind=(visual,np.stack(pictures),enrollment,spoken,mismatch)
    truth=(np.stack(test_image_labels),np.stack(test_voice_labels))
    return blind,truth


def normalize(values):
    span=np.ptp(values)
    if span<=1e-12:
        return np.zeros_like(values)
    return (values-values.min())/span


def winner(row):
    i=int(np.argmax(row))
    return i if row[i]>0 and np.count_nonzero(row==row[i])==1 else HOLD


def proposal(v,a,selector):
    i,j=winner(v),winner(a)
    if HOLD in (i,j):
        return HOLD
    return int(selector[i,j].argmax())


def memory_gate(v,a,selector,engine,reverse=False,reset=False):
    mem=organ.Memory()
    lanes=(1,0) if reverse else (0,1)
    for k,lane in enumerate(lanes):
        if reset and k==1:
            mem=organ.Memory()
        mem=mem.observe(engine,(v,a)[lane],lane)
    values=np.asarray(mem.state).reshape(2,10)
    return proposal(values[0],values[1],selector),mem


def readback(audio,display,w):
    # Independent code paths for 7-segment spatial readback and DTMF.
    coords=((0,2),(2,4),(6,4),(8,2),(6,0),(2,0),(4,2))
    bits=np.array([display[r,c] for r,c in coords])
    rows=np.flatnonzero(np.all(w["display_dictionary"]==bits,axis=1))
    if len(rows)!=1:
        return HOLD
    heard=winner(organ.acoustic(audio.astype(float)/32768.))
    return heard if heard==rows[0] else HOLD


def closed_loop(digit,w):
    if digit==HOLD:
        return HOLD,0
    ans=organ.emit(np.eye(10,dtype=int)[digit])
    check(np.array_equal(ans["display"],ans["frames"][-1]),"rendered frame")
    received=readback(ans["pcm"],ans["frames"][-1],w)
    check(received==digit and ans["text"]==str(received),"rendering mismatch")
    other=organ.emit(np.eye(10,dtype=int)[(digit+1)%10])
    check(readback(other["pcm"],ans["display"],w)==HOLD,"mismatched tone")
    check(readback(ans["pcm"],np.zeros_like(ans["display"]),w)==HOLD,"missing display")
    return received,2


def vote(dist,card_scores,w):
    order=np.argsort(dist,kind="stable")[:int(w["top"])]
    weights=np.exp(-(dist[order]-dist[order[0]])/w["acoustic"][-1])
    inferred=np.argmax(card_scores[order],axis=1)
    return normalize(np.bincount(inferred,weights=weights,minlength=10))


def infer(args,blind,w,arms):
    cards,images,enrollment,spoken,mismatch=blind
    all_images=np.concatenate((cards,images)).reshape(-1,8,8).astype("<f8")/16.
    dense,control=perception.predict(args.root,"0.1B",all_images,args.field)
    check(dense.shape==control.shape==(240,10) and np.isfinite(dense).all(),"visual evidence")
    visual=dense[120:].reshape(12,10,10)
    alternate=control[120:].reshape(12,10,10)
    refs=[acoustic_features(x,w) for row in enrollment for x in row]
    queries=[acoustic_features(x,w) for row in spoken for x in row]
    voice=np.empty_like(visual,dtype="<f8")
    bad=np.empty_like(voice)
    direct=np.empty_like(voice)
    alignment=sha256()
    max_dist_error=0.
    independent=0
    for block in range(12):
        # Two blocks per speaker. Each query sees 100 other-speaker cards.
        which=np.flatnonzero(np.arange(120)//20!=block//2)
        check(len(which)==100,"speaker boundary")
        library=[refs[k] for k in which]
        for j in range(10):
            query=queries[block*10+j]
            d=distances(query,library)
            check(d.shape==(100,) and np.isfinite(d).all(),"distance geometry")
            for pos in (0,49,99):
                max_dist_error=max(max_dist_error,float(abs(d[pos]-slow_distance(query,library[pos]))))
                independent+=1
            alignment.update(d.astype("<f8").tobytes())
            voice[block,j]=vote(d,dense[which],w)
            bad[block,j]=vote(d,dense[mismatch[which]],w)
            direct[block,j]=vote(d,control[which],w)
    check(max_dist_error<1e-12,"DTW scan error")
    engine=hia_q38.CarryNative(args.elf)
    output={a:np.full((12,10,10),-1,dtype="i1") for a in arms}
    verify_count=corruptions=reverse_checks=0
    trace=sha256()
    select=w["selector"]
    for b in range(12):
        for i in range(10):
            v=normalize(visual[b,i].astype("<f8"))
            for j in range(10):
                a=voice[b,j]
                key=(b,i,j)
                y,mem=memory_gate(v,a,select,engine)
                yr,mr=memory_gate(v,a,select,engine,reverse=True)
                check(y==yr and mem==mr,"channel order changed memory")
                trace.update(np.asarray(mem.state+mem.carry,dtype="<i8").tobytes())
                reverse_checks+=1
                y,tests=closed_loop(y,w)
                verify_count+=int(y!=HOLD)
                corruptions+=tests
                output["primary"][key]=y
                output["image_only"][key]=winner(v)
                output["voice_only"][key]=winner(a)
                output["hold"][key]=HOLD
                output["mismatched_support_cards"][key]=memory_gate(v,bad[b,j],select,engine)[0]
                output["shifted_voice_query"][key]=memory_gate(v,voice[b,(j+1)%10],select,engine)[0]
                output["reset_between"][key]=memory_gate(v,a,select,engine,reset=True)[0]
                output["host_same_gate"][key]=proposal(v,a,select)
                output["direct_geometric_control"][key]=memory_gate(
                    normalize(alternate[b,i].astype("<f8")),direct[b,j],select,engine)[0]
    check(all(((z>=0)&(z<=HOLD)).all() for z in output.values()),"unfilled task")
    check(engine.calls==1200*6*2,"native count")
    seals={k:arr_sha(a) for k,a in output.items()}
    return output,dict(arms_sha256=seals,engine=engine.backend,hia_calls=engine.calls,
        primary_calls=2400,primary_mem_sha256=trace.hexdigest(),reverse_exact=reverse_checks,
        primary_proposals_read_back=verify_count,corruptions_rejected=corruptions,
        dtw_pairs=12000,independent_dtw_checks=independent,max_dtw_error=max_dist_error,
        pair_distances_sha256=alignment.hexdigest(),gallery_pixels_sha256=arr_sha(cards),
        query_pixels_sha256=arr_sha(images),visual_scores_sha256=arr_sha(dense),
        primary_vs_host_changed=int(np.count_nonzero(output["primary"]!=output["host_same_gate"])),
        primary_vs_geometry_changed=int(np.count_nonzero(output["primary"]!=output["direct_geometric_control"])))


def metrics(out,vision,voice):
    same=vision[:,:,None]==voice[:,None,:]
    correct=out==vision[:,:,None]
    hold=out==HOLD
    n=int(same.sum())
    m=int((~same).sum())
    good=int((correct&same).sum())
    wrong=int((same&~correct&~hold).sum())
    false=int((~same&~hold).sum())
    issued=int((~hold).sum())
    check(issued==good+wrong+false,"counts")
    return dict(matched=n,unmatched=m,correct_match=good,wrong_digit_on_match=wrong,
                held_on_match=n-good-wrong,unmatched_false_proposals=false,
                unmatched_false_rate=false/m,issued=issued,correct_share_when_issued=good/issued if issued else None,
                balanced_score=.5*(good/n+1-false/m))


def score(output,truth):
    image,audio=truth
    check(all(np.array_equal(np.sort(group),np.arange(10)) for data in truth for group in data),
          "not balanced")
    full={key:metrics(y,image,audio) for key,y in output.items()}
    groups=[]
    for i in range(6):
        pair=slice(i*2,i*2+2)
        groups.append({key:metrics(y[pair],image[pair],audio[pair])["balanced_score"]
                       for key,y in output.items()})
    for key,row in full.items():
        check(abs(np.mean([q[key] for q in groups])-row["balanced_score"])<1e-12,"macro mismatch")
    return full,groups


def run(args):
    protocol=HERE/"cross_organ_protocol.json"
    check(forge.sha(protocol)==PROTOCOL and __debug__,"protocol changed or checks disabled")
    arms=json.loads(protocol.read_text())["arms"]
    w=load_weights(args.weights)
    blind,truth=assemble(args)
    output,checks=infer(args,blind,w,arms)
    print("Sealed",checks["arms_sha256"]["primary"],flush=True)
    scores,groups=score(output,truth)
    return dict(schema="hepta.cross-organ.offline.v1",prespecified_sha256=PROTOCOL,
        scope="120 genuine speech queries and 120 handwritten targets; Cartesian pairs are synthetic",
        physical_devices=0,proposals_only=True,gradient_steps=0,optimizer_steps=0,
        supervised_reference_pairs=120,speaker_disjoint_reference_pairs_per_query=100,
        speakers=6,recordings_disjoint=True,unique_handwritten_images=240,
        data=dict(fsdd_commit=extra.source_index()["commit"],reference_index=extra.LOCK,query_index=span.LOCK,
                  optical_tra_tes_git_blobs=list(unseen.BLOBS)),
        source_sha256={p.name:forge.sha(p) for p in [Path(__file__),*[Path(m.__file__) for m in
             (forge,perception,extra,span,unseen,organ,hia_q38)]]},
        parent_sha256=forge.sha(args.root/"0.1B"/"manifest.json"),field_sha256=perception.EXPECTED,
        organ_sha256=organ.signature(),elf_sha256=hia_q38.ELF,weights_sha256=forge.sha(args.weights),
        weight_identity={k:dict(sha256=arr_sha(v),shape=list(v.shape),dtype=v.dtype.str) for k,v in w.items()},
        checks=checks,scores=scores,anonymous_speaker_balanced_scores=groups)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights",required=True,type=Path)
    parser.add_argument("--compile",action="store_true")
    for name in ("root","field","support","query","images","elf","out"):
        parser.add_argument("--"+name,type=Path)
    args=parser.parse_args()
    if args.compile:
        with args.weights.open("xb") as f:
            np.savez_compressed(f,**design())
        load_weights(args.weights)
        print(forge.sha(args.weights))
    else:
        check(all((args.root,args.field,args.support,args.query,args.images,args.elf,args.out)),"missing run argument")
        check(not args.out.exists(),"output path must be new")
        result=run(args)
        with args.out.open("x") as f:
            json.dump(result,f,indent=2,allow_nan=False)
            f.write("\n")
        for k,row in result["scores"].items():
            print(k,round(row["balanced_score"],5),row["correct_match"],row["unmatched_false_proposals"])
