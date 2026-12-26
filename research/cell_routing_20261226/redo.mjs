import {getPanel,hash} from "./dialogue_rebuild.mjs"
import {pathToFileURL} from "node:url"

export function replay(train,dev,hash,depth=0) {
    const N=26,D=65,S=1<<24,H=16,session=20261226,budget=96089
    const vec=(n=D)=>new Float64Array(n)
    function assert(x,note="invariant") {if(!x) throw Error(note)}
    function dot(x,y) {
        let s=0
        for(let i=0;i<x.length;++i)s+=x[i]*y[i]
        return s
    }
    function product(A,x) {
        const z=vec()
        for(let i=0,k=0;i<D;i++)for(let j=0;j<D;j++)z[i]+=x[j]*A[k++]
        return z
    }
    const cells=Array.from({length:N},()=>({A:vec(D*D),b:vec(),n:0}))
    const reference=vec(D*D),target=vec(),active=new Uint8Array(D)
    for(let i=0;i<train.y.length;i++){
        const c=cells[train.source[i]]
        let j=0
        for(let k=0;k<D;k++)if(train.x[i*D+k])active[j++]=k
        for(let p=0;p<j;p++){
            const row=active[p]
            c.b[row]+=train.y[i]
            for(let q=0;q<j;q++)c.A[row*D+active[q]]++
        }
        c.n++
    }
    // Independent accumulation, with all zero columns explicitly traversed.
    for(let k=0;k<D;k++){
        for(let i=0,base=0;i<train.y.length;i++,base+=D){
            if(!train.x[base+k]) continue
            target[k]+=train.y[i]
            for(let j=0;j<D;j++)reference[k*D+j]+=train.x[base+j]
        }
        reference[k*D+k]+=4
    }
    for(let i=0;i<D*D;i++)assert(reference[i]===cells.reduce((s,c)=>s+c.A[i],0)+(i%(D+1)===0?4:0))
    for(let i=0;i<D;i++)assert(target[i]===cells.reduce((s,c)=>s+c.b[i],0))
    function cholesky(A,b) {
        const L=vec(D*D),x=b.slice()
        for(let i=0;i<D;i++){
            for(let j=0;j<=i;j++){
                let v=A[i*D+j]
                for(let k=0;k<j;k++)v-=L[i*D+k]*L[j*D+k]
                if(i===j){assert(v>0);L[i*D+i]=Math.sqrt(v)}
                else {L[i*D+j]=v/L[j*D+j];x[i]-=L[i*D+j]*x[j]}
            }
            x[i]/=L[i*D+i]
        }
        for(let i=D-1;i>=0;i--){
            for(let j=i+1;j<D;j++)x[i]-=L[j*D+i]*x[j]
            x[i]/=L[i*D+i]
        }
        return x
    }
    function decide(w) {
        return dev.y.map((_,i)=>+(dot(w,dev.x.subarray(i*D,i*D+D))>=0.33))
    }
    const exact=cholesky(reference,target),baseline=decide(exact)
    function score(pred) {
        let tp=0,tn=0,diffs=0
        for(let i=0;i<pred.length;i++){
            if(pred[i]!==baseline[i])diffs++
            if(pred[i]===dev.y[i])pred[i]?tp++:tn++
        }
        return {tp,tn,diffs,decision_digest:hash(pred).hex}
    }
    const early=[[0,0,"r"],[2,1,"q"],[2,1,"r"],[2,1,"r"],[11,5,"q"],
                 [23,8,"r"],[1,11,"r"],[23,12,"q"],[16,18,"r"],[4,21,"q"],
                 [8,28,"r"],[25,35,"q"]]
    const late=[[4,36,"r"],[13,36,"q"],[25,36,"r"]]
    function same(a,b) {
        if(a.length!==b.length)return false
        for(let i=0;i<a.length;i++)if(a[i]!==b[i])return false
        return true
    }
    // Header is little-endian (u32 session, u32 rank, u32 step, u32 reply flag).
    // All scalars in body are little-endian binary64, even counts.
    function size(step,reply) {
        return H+(step===0?(reply?1+2*D:0):D)*8
    }
    function packet(rank,step,reply,data) {
        const out=new Uint8Array(H+data.length*8),v=new DataView(out.buffer)
        v.setUint32(0,session,true);v.setUint32(4,rank,true)
        v.setUint32(8,step,true);v.setUint32(12,reply,true)
        for(let i=0;i<data.length;i++)v.setFloat64(H+i*8,data[i],true)
        return out
    }
    function parse(m,rank,step,reply) {
        if(!(m instanceof Uint8Array)||m.length!==size(step,reply))throw Error("size")
        const v=new DataView(m.buffer,m.byteOffset,m.byteLength)
        if(v.getUint32(0,true)!==session||v.getUint32(4,true)!==rank||
           v.getUint32(8,true)!==step||v.getUint32(12,true)!==reply)throw Error("header")
        const data=vec((m.length-H)/8)
        for(let i=0;i<data.length;i++){
            data[i]=v.getFloat64(H+i*8,true)
            if(!Number.isFinite(data[i]))throw Error("finite")
        }
        return data
    }
    function worker(rank) {
        const cell=cells[rank]
        let step=-1,prev=null,response=null,count=0,hits=0
        return {
            stats(){return {step,count,hits}},
            send(m){
                if(!(m instanceof Uint8Array)||m.length<H)throw Error("header")
                const k=new DataView(m.buffer,m.byteOffset,m.byteLength).getUint32(8,true)
                if(k>36||(k!==step+1&&k!==step))throw Error("sequence")
                const x=parse(m,rank,k,0)
                if(k===step){
                    if(!same(m,prev))throw Error("conflict")
                    hits++
                    return response.slice()
                }
                const y=k?product(cell.A,x):[cell.n,...cell.b,...cell.b.map((_,j)=>cell.A[j*D+j])]
                if(!y.every(Number.isFinite))throw Error("overflow")
                const next=packet(rank,k,1,y)
                prev=m.slice();response=next;step=k;count++
                return next.slice()
            }
        }
    }
    function collector(step) {
        const seen=new Map(),sum=vec(step?D:1+2*D)
        return {
            accept(rank,p){
                if(!Number.isInteger(rank)||rank<0||rank>=N)throw Error("rank")
                const x=parse(p,rank,step,1)
                if(seen.has(rank)){
                    if(!same(seen.get(rank),p))throw Error("conflict")
                    return false
                }
                seen.set(rank,p.slice())
                for(let i=0;i<x.length;i++)sum[i]+=x[i]
                return true
            },
            complete(){
                if(seen.size!==N)throw Error("incomplete")
                return sum.slice()
            }
        }
    }
    function controls(){
        let total=0
        const w=worker(0),first=packet(0,0,0,[]),z=packet(0,1,0,vec()),bad=z.slice()
        bad[H]=1
        function reject(f,why){
            const snap=JSON.stringify(w.stats())
            let got=""
            try{f()}catch(e){got=e.message}
            assert(got===why&&JSON.stringify(w.stats())===snap,why)
            total++
        }
        reject(()=>w.send(z),"sequence")
        const r=w.send(first)
        const wrong=first.slice();wrong[0]^=1
        reject(()=>w.send(wrong),"header")
        reject(()=>w.send(packet(1,1,0,vec())),"header")
        reject(()=>w.send(packet(0,1,1,vec())),"header")
        reject(()=>w.send(z.slice(1,3)),"header")
        reject(()=>w.send(z.slice(0,-1)),"size")
        reject(()=>w.send(packet(0,1,0,vec().fill(NaN))),"finite")
        reject(()=>w.send(packet(0,1,0,vec().fill(Number.MAX_VALUE))),"overflow")
        const good=w.send(z)
        reject(()=>w.send(first),"sequence")
        reject(()=>w.send(bad),"conflict")
        const c=collector(1)
        reject(()=>c.accept(0,r),"size")
        reject(()=>c.accept(1,good),"header")
        reject(()=>c.accept(26,good),"rank")
        assert(c.accept(0,good))
        good[H]^=1
        reject(()=>c.accept(0,good),"conflict")
        assert(!c.accept(0,w.send(z)))
        reject(()=>c.complete(),"incomplete")
        return total
    }
    function run(losses){
        const peers=cells.map((_,j)=>worker(j)),hist=[]
        let bytes=0,requests=0,responses=0,unique=0,reserved=0,charged=0,miss=0
        const state=()=>{
            const get=key=>peers.reduce((s,w)=>s+w.stats()[key],0)
            return {bytes,requests,responses,unique,reserved,charged,miss,
                    computed:get("count"),reused:get("hits")}
        }
        function collect(step,x){
            const bank=collector(step)
            for(let j=0;j<N;j++){
                const q=packet(j,step,0,x)
                while(true){
                    const event=losses[miss]
                    const kind=event&&event[0]===j&&event[1]===step?event[2]:""
                    requests++;bytes+=q.length
                    if(kind!=="q"){
                        const r=peers[j].send(q)
                        bytes+=r.length;responses++
                        if(kind!=="r"){
                            assert(bank.accept(j,r)&&!bank.accept(j,r))
                            unique++
                            break
                        }
                    }
                    miss++
                    const cost=step===36?33330:8374
                    if(reserved+cost>budget)throw Error("stop")
                    reserved+=cost
                    charged++
                }
            }
            return bank.complete()
        }
        try{
            const info=collect(0,[])
            assert(info[0]===train.y.length)
            const b=info.slice(1,1+D),diag=info.slice(1+D).map(t=>t+4)
            assert(b.every((v,j)=>v===target[j]&&diag[j]===reference[j*(D+1)]))
            const w=vec(),r=b.slice(),z=r.map((v,k)=>v/diag[k]),p=z.slice()
            let rho=dot(r,z)
            for(let t=1;t<=35;t++){
                const ap=collect(t,p).map((a,k)=>a+4*p[k])
                const a=rho/dot(p,ap)
                assert(a>0&&Number.isFinite(a))
                for(let j=0;j<D;j++){
                    w[j]+=a*p[j]
                    r[j]-=a*ap[j]
                    z[j]=r[j]/diag[j]
                }
                const next=dot(r,z)
                for(let j=0;j<D;j++)p[j]=z[j]+next/rho*p[j]
                rho=next
                if([1,4,8,16,24,35].includes(t)){
                    const e=w.map((v,j)=>v-exact[j])
                    hist.push([t,0.5*dot(e,product(reference,e))])
                }
            }
            const W=w.map(v=>Math.round(v*S))
            assert(train.y.length*W.reduce((s,v)=>s+Math.abs(v),0)+4*Math.max(...W.map(Math.abs))<2**53)
            const raw=collect(36,W).map((a,k)=>a+4*W[k])
            assert(miss===losses.length)
            const check=product(reference,W)
            assert(raw.every((v,j)=>v===check[j]&&Number.isSafeInteger(v)))
            let R=0n
            for(let i=0;i<D;i++)R+=(BigInt(raw[i])-BigInt(b[i])*BigInt(S))**2n
            const gapBound=Number(R)/(8*S*S)
            const fit=W.map(t=>t/S),e=fit.map((v,j)=>v-exact[j])
            const gap=0.5*dot(e,product(reference,e))
            assert(gap<=gapBound+1e-14)
            const st=state()
            assert(st.computed===N*37&&st.unique===N*37&&st.reused===losses.filter(a=>a[2]==="r").length)
            return {counts:st,candidate:{fixed24:hash(W).hex,gap,gradient_bound:gapBound,
                residual_square:R.toString(),dev:score(decide(fit)),iterations:hist}}
        }catch(e){
            if(e.message!=="stop")throw e
            return {counts:state(),candidate:null}
        }
    }
    const trials=[[0,0],[11,0],[7,1],[3,2],[12,0],[8,1],[4,2],[0,3]]
    let base=null
    const cases=trials.map(([a,b],idx)=>{
        const scenario=[...early.slice(0,a),...late.slice(0,b)]
        const {counts,candidate}=run(scenario)
        if(!idx)base=candidate
        const allowed=a+4*b<=11
        assert((candidate!==null)===allowed)
        if(allowed)assert(JSON.stringify(candidate)===JSON.stringify(base))
        return {a,b,...counts,published:!!candidate,match:allowed?true:null}
    })
    assert(base)
    const single={trials:0,computed:0,reused:0,requests:0,responses:0,bytes:0}
    if(depth){
        for(let k=0;k<37;k++)for(let j=0;j<N;j++)for(let kind of ["q","r"]){
            const {counts,candidate}=run([[j,k,kind]])
            assert(JSON.stringify(candidate)===JSON.stringify(base))
            single.trials++
            for(const key of Object.keys(single))if(key!=="trials")single[key]+=counts[key]
        }
    }
    return {inputs:[train.y.length,dev.y.length],sizes:cells.map(c=>c.n),
        rejected_controls:controls(),reference:score(baseline),base,cases,single}
}

if (process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
    const dir=process.argv[2]
    console.log(JSON.stringify(replay(getPanel(dir,"train"),getPanel(dir,"dev"),hash,Number(process.argv[3]||0)),null,2))
}
