"use strict";
// Anonymous 8 kHz recognizer. No corpus, challenge labels, grants or device interfaces.
const {features,even,line,seq}=require("./sayroute_echo.cjs");
const F=27,limit=11408507,cap=2**26;
const source="b0ebe52dee0cad09eed18e6b3e30de896e1590c409a904267091db346ab01ae0";
const heads=["winner","pos","veto","sharedMin","typedMin","sharedSplit","typedSplit"];
const need=(ok,why)=>{if(!ok)throw Error(why)};
function workspace(bank){
    const stride=Math.max(...bank.map(v=>v.all.length))+1;
    return {buf:Array.from({length:5},()=>new Float64Array(stride)),bytes:5*stride*8};
}
function pathBoth(x,y,q,r,space){
    // Feed each full row to the voiced program before discarding the local costs.
    let [prev,curr,corePrev,coreCurr,local]=space.buf;
    const n=x.all.length,m=y.all.length,a=x.voiced,b=y.voiced,vm=b.length;
    prev.fill(Infinity,1,m+1);prev[0]=0;
    corePrev.fill(Infinity,1,vm+1);corePrev[0]=0;
    let taken=0;
    for(let i=0;i<n;i++){
        const p=i*F;
        curr[0]=Infinity;
        for(let j=0;j<m;j++){
            const t=j*F;
            let d=0;
            d+=(q[p+0]-r[t+0])**2;
            d+=(q[p+1]-r[t+1])**2;
            d+=(q[p+2]-r[t+2])**2;
            d+=(q[p+3]-r[t+3])**2;
            d+=(q[p+4]-r[t+4])**2;
            d+=(q[p+5]-r[t+5])**2;
            d+=(q[p+6]-r[t+6])**2;
            d+=(q[p+7]-r[t+7])**2;
            d+=(q[p+8]-r[t+8])**2;
            d+=(q[p+9]-r[t+9])**2;
            d+=(q[p+10]-r[t+10])**2;
            d+=(q[p+11]-r[t+11])**2;
            d+=(q[p+12]-r[t+12])**2;
            d+=(q[p+13]-r[t+13])**2;
            d+=(q[p+14]-r[t+14])**2;
            d+=(q[p+15]-r[t+15])**2;
            d+=(q[p+16]-r[t+16])**2;
            d+=(q[p+17]-r[t+17])**2;
            d+=(q[p+18]-r[t+18])**2;
            d+=(q[p+19]-r[t+19])**2;
            d+=(q[p+20]-r[t+20])**2;
            d+=(q[p+21]-r[t+21])**2;
            d+=(q[p+22]-r[t+22])**2;
            d+=(q[p+23]-r[t+23])**2;
            d+=(q[p+24]-r[t+24])**2;
            d+=(q[p+25]-r[t+25])**2;
            d+=(q[p+26]-r[t+26])**2;
            const c=local[j]=d/(1+.45*d);
            curr[j+1]=Math.min(prev[j]+2*c,Math.min(prev[j+1],curr[j])+.035+c);
        }
        let tmp=prev;prev=curr;curr=tmp;
        if(taken<a.length&&i===a[taken]){
            coreCurr[0]=Infinity;
            for(let j=0;j<vm;j++){
                const c=local[b[j]];
                coreCurr[j+1]=Math.min(corePrev[j]+2*c,Math.min(corePrev[j+1],coreCurr[j])+.035+c);
            }
            tmp=corePrev;corePrev=coreCurr;coreCurr=tmp;
            taken++;
        }
    }
    need(taken===a.length,"voiced projection");
    return (2*(prev[m]/(n+m))+corePrev[vm]/(a.length+vm))/3;
}
function distance(x,y,space){
    let best=Infinity;
    for(const t of x.scales){
        const value=pathBoth(x,y,t.z,y.z,space)+t.penalty;
        best=Math.min(best,value);
    }
    return best+.12*(x.burst-y.burst)**2;
}
function positions(idx){
    need(Number.isInteger(idx)&&idx>=0&&idx<168,"index");
    return idx<120?[Math.floor(idx/20),Math.floor(idx/2)%10]:
           [Math.floor((idx-120)/8),10+Math.floor((idx-120)/2)%4];
}
function vote(x,bank,w,held,log){
    if(!x)return null;
    const d=bank.map((y,i)=>{
        const [speaker]=positions(i);
        if(speaker===held)return null;
        log.comparisons++;
        if(held>=0)log.cross[held][speaker]++;
        return distance(x,y,w);
    });
    const result=seq(14,k=>{
        const costs=[];
        for(let speaker=0;speaker<6;speaker++)if(speaker!==held){
            const i=k<10?20*speaker+2*k:120+8*speaker+2*(k-10);
            need(d[i]!==null&&d[i+1]!==null,"speaker exclusion");
            costs.push(Math.min(d[i],d[i+1]));
        }
        costs.sort((a,b)=>a-b);
        return even(16777216*((2*costs[0]+costs[1])/3));
    });
    need(result.every(v=>Number.isInteger(v)&&v>=0&&v<=cap),"Q24");
    return result;
}
function point(row){
    const digits=row.slice(0,10),[m,n]=digits.slice().sort((a,b)=>a-b);
    return [digits.indexOf(m),m,n,Math.min(...row.slice(10))];
}
function veto([,m,n,u]){
    return m<=limit&&965*n>1035*m&&965*u>1035*m;
}
function covers([d,m,n,u],[e,p,q,v],typed,split){
    if(m>p||typed&&d!==e)return false;
    const stronger=(a,b)=>BigInt(a-m)*BigInt(Math.max(p+b,1))>=BigInt(b-p)*BigInt(Math.max(m+a,1));
    return split?stronger(n,q)&&stronger(u,v):stronger(Math.min(n,u),Math.min(q,v));
}
function act(row,errors){
    if(!row)return Array(7).fill(10);
    const t=point(row),[d,m,n]=t;
    const pass=m<=limit&&965*n>1035*m;
    const root=veto(t);
    const yes=(typed,split)=>root&&!errors.some(c=>covers(c,t,typed,split))?d:10;
    return [d,pass?d:10,root?d:10,yes(false,false),yes(true,false),yes(false,true),yes(true,true)];
}
function writeFront(all){
    const relevant=all.filter(veto);
    const front=relevant.filter((v,i)=>!relevant.some((w,j)=>i!==j&&covers(w,v,true,true)&&
                                                      (j<i||!covers(v,w,true,true))));
    return {front,counts:{mistakes:all.length,originalAllowed:relevant.length,weights:front.length}};
}
function descriptor(x,encode){
    // Explicit little-endian binary64. No file names, query identifiers or source audio.
    const values=x.scales[0].z,buf=new Uint8Array(values.length*8),view=new DataView(buf.buffer);
    for(const [i,v] of values.entries())view.setFloat64(8*i,v,true);
    return {frames:x.all.length,voiced:x.voiced,burst:x.burst,z:encode(buf)};
}
function recover(pack,decode){
    need(pack.codec==="saymargin.row.v1"&&pack.templates===source&&pack.bank.length===168,"identity");
    return pack.bank.map(({frames,voiced,burst,z})=>{
        const bytes=decode(z),view=new DataView(bytes.buffer,bytes.byteOffset,bytes.length);
        need(Number.isInteger(frames)&&frames>0&&frames<=98&&bytes.length===frames*F*8,"descriptor");
        need(voiced.length>0&&voiced.every((i,j)=>Number.isInteger(i)&&i>=0&&i<frames&&(!j||voiced[j-1]<i)),"core");
        const t=Float64Array.from({length:frames*F},(_,j)=>view.getFloat64(8*j,true));
        need(t.every(Number.isFinite)&&Number.isFinite(burst),"finite");
        return {all:seq(frames,i=>i),voiced,burst,z:t};
    });
}
if(typeof module!=="undefined")module.exports={features,line,seq,limit,cap,source,heads,need,workspace,distance,
    positions,vote,point,veto,covers,act,writeFront,descriptor,recover};
