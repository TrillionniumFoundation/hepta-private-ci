"""Score the physically edited inference path one actual Q48 distribution at a time."""
from runtime import *
import hashlib
sys.path.insert(0,str(THIS.parent/'causal_lag2_20261229'))
from select2 import offsets
from selection import BOOKS,WIDTH

def precise(head,ctx,y,base):
    # Same edited distribution before intermediate rounding, with exact integer arithmetic.
    a,b=int(base[y]),Q
    for d,g in enumerate(GAIN,1):
        if d>len(ctx):break
        row=head.v.get(ctx[-d:])
        if row:
            a,b=g*a+row[y]*b,(g+sum(row.values()))*b
    check(0<a<=b and b.bit_length()<=109,'range')
    return -math.log(a/b)


def replay(tables,folder,which,op):
    third=which=='authors'
    roster=BOOKS if not third else json.loads((THIS.parent/'causal_newbooks_20261229/SOURCES.json').read_bytes())['books']
    src=THIS.parent/'causal_lag2_20261229'/which
    report=json.loads((src/'report.json').read_bytes())
    parts=[]
    for j in range(report['parts']):
        with np.load(src/f'loss-{j:02}.npz',allow_pickle=False) as x:parts.append(x['loss'])
    lost=np.concatenate(parts)
    check(digest(lost)==report['loss'] and len(lost)==len(roster),'archive')
    arms=report['methods']
    n=lost.shape[2]
    a=[load_table(tables,size) for size in SIZES]
    hits=[0,0,0]
    top=[0,0,0]
    errors=[]
    exact_errors=[]
    exact_sums=[]
    deviations=[]
    extreme=0.0
    sums=[]
    peak=0
    wire=hashlib.sha256()
    for i,entry in enumerate(roster):
        data=(folder/entry['file']).read_bytes()
        check(sha(data)==entry['sha256'],'book identity')
        slots=offsets(entry,third)
        check(slots==report['records'][i]['positions'] and len(slots)==n,'positions')
        losses=np.empty((3,n,5,2))
        exact=np.empty((3,n,5))
        for j,start in enumerate(slots):
            raw=data[start:start+WIDTH]
            common=raw[64:]
            raw_y=common[1:]
            h=Head()
            h.support(raw[:64])
            keys=[f.encode(common[:-1]) for f,t in a]
            scores=np.empty((3,320,2))
            rational=np.empty((3,320))
            for index,y in enumerate(raw_y):
                if index in (0,256):
                    b=h.pack()
                    h=Head.unpack(b,sha(b))
                    wire.update(b)
                    peak=max(peak,len(b))
                ctx=common[max(0,index-4):index+1]
                for k,(_,table) in enumerate(a):
                    prior=table[keys[k][index]]
                    new=h.emit(prior,ctx,op)
                    actual,old=mass(new),mass(prior)
                    hits[k]+=int(actual.argmax()==y)
                    top[k]+=int(old.argmax()==y)
                    scores[k,index]=[-math.log(int(z[y])/Q) for z in (actual,old)]
                    rational[k,index]=precise(h,ctx,y,old)
                    extreme=max(extreme,abs(rational[k,index]-scores[k,index,0]))
                h.learned(ctx,y)
            for k,lag in enumerate([0,32,128,256]):exact[:,j,k]=rational[:,lag:lag+64].mean(1)
            exact[:,j,4]=rational.mean(1)
            for k,lag in enumerate([0,32,128,256]):losses[:,j,k]=scores[:,lag:lag+64].mean(1)
            losses[:,j,4]=scores.mean(1)
        ref=np.take(lost[i],[arms.index('edited'),arms.index('frozen')],axis=-1)
        err=np.max(abs(losses-ref))
        exact_err=float(np.max(abs(exact-ref[:,:,:,0])))
        exact_errors.append(exact_err)
        exact_sums.append(exact.mean(1).tolist())
        if err>=2e-7:
            bad=np.unravel_index(abs(losses-ref).argmax(),losses.shape)
            deviations.append(dict(book_index=i,worst=list(map(int,bad)),error=float(err),
                                   count=int((abs(losses-ref)>=2e-7).sum())))
        check(exact_err<2e-7,'rational error')
        errors.append(float(err))
        sums.append(losses.mean(1).tolist())
        print(which,i+1,err,op.calls,file=sys.stderr,flush=True)
    means=np.mean(sums,axis=0)
    return dict(group=which,reference=report['loss'],maximum_mean_error=max(errors),
        worst_by_book=errors,q48_passed=not deviations,q48_failures=deviations,
        largest_single_log_drift=extreme,limit=2e-7,rational_worst_by_book=exact_errors,
        rational_means=np.mean(exact_sums,axis=0).tolist(),edited_frozen_mean=means.tolist(),all_targets=n*len(roster)*320*3,
        edited_correct=list(map(int,hits)),parent_correct=list(map(int,top)),
        field_sha256=wire.hexdigest(),peak_snapshot=peak,restores=2*n*len(roster),
        native_calls=op.calls,cumulative_words_verified=op.calls*256,
        hia=op.identity,external_actions=0)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tables',type=Path)
    p.add_argument('books',type=Path)
    p.add_argument('group',choices=['slots','authors'])
    a=p.parse_args()
    print(json.dumps(replay(a.tables,a.books,a.group,Kernel()),indent=2))
