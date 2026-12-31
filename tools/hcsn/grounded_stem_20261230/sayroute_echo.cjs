"use strict";
// Pure JS reproduction of the acoustic part. Caller supplies anonymous 8 kHz PCM only.
const TINY=1e-12,warps=[.88,.94,1,1.06,1.12],F=27;
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const sumv=a=>a.reduce((x,y)=>x+y,0);
const preWindow=seq(200,i=>.54-.46*Math.cos(2*Math.PI*i/199));
const perm=seq(256,i=>parseInt(i.toString(2).padStart(8,"0").split("").reverse().join(""),2));
const cos=seq(128,i=>Math.cos(2*Math.PI*i/256)),sin=seq(128,i=>-Math.sin(2*Math.PI*i/256));
const dct=seq(12,k=>seq(28,j=>Math.sqrt(2/28)*Math.cos(Math.PI*(k+1)*(j+.5)/28)));
const filters=warps.map(s=>{
    const lo=Math.log1p(80/700),hi=Math.log1p(3400/700);
    const marks=seq(30,i=>700*Math.expm1(lo+(hi-lo)*i/29));
    return seq(28,i=>{
        const a=marks[i],b=marks[i+1],c=marks[i+2];
        const weights=seq(129,k=>{
            const f=8000*k*s/256;
            return Math.max(0,Math.min((f-a)/(b-a),(c-f)/(c-b)));
        });
        const den=Math.max(TINY,sumv(weights));
        return weights.map((x,j)=>[x/den,j]).filter(t=>t[0]>0);
    });
});
function clean(raw){
    const dv=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
    const size=raw.length/2,v=new Float64Array(size);
    for(let i=0;i<size;i++)v[i]=dv.getInt16(i*2,true);
    const sorted=v.slice().sort();
    const median=(sorted[Math.floor((size-1)/2)]+sorted[Math.floor(size/2)])/2;
    const peak=Math.max(sorted[size-1]-median,median-sorted[0]);
    if(!size||peak<3)return null;
    for(let i=0;i<size;i++)v[i]=(v[i]-median)/peak;
    let start=size,end=-1;
    for(let i=0;i<size;i++){
        let a=0;
        for(let j=Math.max(0,i-20);j<=Math.min(size-1,i+20);j++)a+=Math.abs(v[j])/41;
        if(a>=.0075){start=Math.min(i,start);end=i}
    }
    if(start>end)return null;
    const x=v.subarray(Math.max(0,start-40),Math.min(size,end+41));
    return x.length>=200&&x.reduce((a,b)=>a+b*b,0)>=1?x:null;
}
function spectrum(x,offset){
    let norm=0,zcr=0;
    const re=new Float64Array(256),im=new Float64Array(256);
    for(let i=0;i<200;i++){
        const j=i+offset,value=x[j];
        norm+=value*value;
        if(i&&value*x[j-1]<0)zcr++;
        re[perm[i]]=(j?value-.96*x[j-1]:value)*preWindow[i];
    }
    for(let n=2;n<=256;n*=2){
        const d=n/2;
        for(let b=0;b<256;b+=n)for(let t=0;t<d;t++){
            const i=b+t,j=i+d,angle=t*256/n;
            const r=cos[angle]*re[j]-sin[angle]*im[j],v=cos[angle]*im[j]+sin[angle]*re[j];
            re[j]=re[i]-r;im[j]=im[i]-v;
            re[i]+=r;im[i]+=v;
        }
    }
    const power=seq(129,k=>re[k]*re[k]+im[k]*im[k]);
    const hiss=Math.sqrt(sumv(power.slice(82))/(sumv(power)+TINY));
    return {power,energy:Math.sqrt(norm/200+TINY),zcr:zcr/199,hiss};
}
function features(raw,bank){
    const x=clean(raw);
    if(!x)return null;
    const T=1+Math.floor((x.length-200)/80);
    const frames=seq(T,t=>spectrum(x,t*80));
    const peak=Math.max(...frames.map(f=>f.energy)),voiced=[];
    const extra=frames.map(({energy,zcr,hiss},i)=>{
        const v=.15*Math.max(-5,Math.log(energy/peak));
        if(v>=-.15*Math.log(10)&&zcr<=.4)voiced.push(i);
        return [v,.45*zcr,.57*hiss];
    });
    const burst=Math.tanh(8*Math.max(...extra.slice(0,10).map(x=>x[1])));
    const scales=(bank?[2]:[0,1,2,3,4]).map(k=>{
        let mx=0;
        const mel=frames.map(({power})=>filters[k].map(weights=>{
            let x=0;for(const [w,f] of weights)x+=w*power[f];mx=Math.max(mx,x);return x;
        }));
        const means=new Float64Array(12);
        const cep=mel.map(row=>{
            const logs=row.map(v=>Math.log(Math.max(v,mx*1e-7+TINY)));
            return dct.map((base,j)=>{
                let d=0;for(let u=0;u<28;u++)d+=base[u]*logs[u];
                means[j]+=d/T;return d;
            });
        });
        for(const xs of cep){
            let squared=9;
            for(let j=0;j<12;j++){
                xs[j]=(xs[j]-.58*means[j])/Math.sqrt(1+((j+1)/9)**2);
                squared+=xs[j]*xs[j];
            }
            for(let j=0;j<12;j++)xs[j]/=Math.sqrt(squared);
        }
        const z=new Float64Array(T*F),mean=new Float64Array(F);
        for(let t=0;t<T;t++){
            const p=t*F,before=cep[Math.max(0,t-2)],after=cep[Math.min(T-1,t+2)];
            for(let i=0;i<12;i++){z[p+i]=cep[t][i];z[p+12+i]=(after[i]-before[i])*.25}
            for(let i=0;i<3;i++)z[p+24+i]=extra[t][i];
            for(let i=0;i<F;i++)mean[i]+=z[p+i]/T;
        }
        return {z,mean,penalty:.12*Math.abs(Math.log(warps[k]))};
    });
    const ids=seq(T,i=>i);
    return {scales,all:ids,voiced:voiced.length?voiced:ids,burst};
}

function path(cost,stride,a,b){
    // Scalar dynamic program with distinct diagonal and insertion operations.
    let prev=new Float64Array(b.length+1).fill(Infinity),curr=new Float64Array(b.length+1);
    prev[0]=0;
    for(let i=0;i<a.length;i++){
        curr[0]=Infinity;
        const row=a[i]*stride;
        for(let j=0;j<b.length;j++){
            const d=cost[row+b[j]];
            curr[j+1]=Math.min(prev[j]+2*d,Math.min(prev[j+1],curr[j])+.035+d);
        }
        let temp=prev;prev=curr;curr=temp;
    }
    return prev[b.length]/(a.length+b.length);
}
function distances(test,ref){
    let spectral=Infinity,full=Infinity;
    const a=test.all.length,b=ref.all.length;
    const r=ref.scales[0],matrix=new Float64Array(a*b);
    for(const {mean,z,penalty} of test.scales){
        let u=0;
        for(let f=0;f<F;f++)u+=(mean[f]-r.mean[f])**2;
        spectral=Math.min(spectral,u+penalty);
        for(let i=0,k=0;i<a;i++)for(let j=0;j<b;j++,k++){
            const m=i*F,n=j*F;
            let v=0;
            for(let f=0;f<F;f++)v+=(z[m+f]-r.z[n+f])**2;
            matrix[k]=v/(1+.45*v);
        }
        const score=(2*path(matrix,b,test.all,ref.all)+path(matrix,b,test.voiced,ref.voiced))/3;
        full=Math.min(full,score+penalty);
    }
    return [spectral,full+.12*(test.burst-ref.burst)**2];
}
function nearest(a){
    let best=0;
    for(let i=1;i<a.length;i++)if(a[i]<a[best])best=i;
    return best;
}
function even(x){
    const n=Math.floor(x),d=x-n;
    return n+Number(d>.5||d===.5&&n%2===1);
}
function estimate(query,references){
    const signal=features(query,false);
    if(!signal)return null;
    const z=references.map(ref=>distances(signal,ref));
    const staticIndex=nearest(z.map(v=>v[0])),dtwIndex=nearest(z.map(v=>v[1]));
    const scores=seq(10,i=>{
        const votes=seq(3,j=>{
            const k=20*j+2*i;
            return Math.min(z[k][1],z[k+1][1]);
        }).sort((x,y)=>x-y);
        return even(((2*votes[0]+votes[1])/3)*16777216);
    });
    return [staticIndex,dtwIndex,scores];
}

function choices(row){
    if(row===null)return [10,10,10,10,10];
    const [a,b,v]=row,d=nearest(v),[m,n]=v.slice().sort((x,y)=>x-y);
    const gate=m<=11408507&&(n-m)*1000>(n+m)*35;
    return [0,Math.trunc(a/2)%10,Math.trunc(b/2)%10,d,gate?d:10];
}
const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==="object"?
    Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
const line=x=>JSON.stringify(canonical(x))+"\n";
function sealRows(evidence,meta,sha){
    const rows=evidence.map(choices),heads=["constant","static","nearest","balanced","gate"];
    const p={signal:meta.queries.sha256,source:meta.files["sayroute_infer.py"],weights:meta.bank.sha256,
             vm:meta.vm,heads,rows,evidence};
    const body=line(p),anchor=sha(body),offer=sha(line({anchor,heads,rows}));
    if(body.length!==meta.prediction.bytes||anchor!==meta.prediction.sha256||offer!==meta.offer.sha256)
        throw Error("reconstruction differs");
    const active=evidence.filter(Boolean).length;
    return {templates:60,inputs:rows.length,active,silence:rows.length-active,distances:60*active,
            nearestIndices:2*active,q24:10*active,proposals:5*rows.length,
            evidence:sha(line(evidence)),offer,anchor,vmMetadataCopied:true};
}

function getInputs(templates,queries,meta,sha,decode,counts){
    for(const [k,raw] of [["templates",templates],["queries",queries]])
        if(sha(raw)!==meta[k].sha256||raw.length!==meta[k].bytes)throw Error(k);
    const inputs=[templates,queries].map((v,index)=>{
        const r=JSON.parse(v);
        if(r.length!==counts[index])throw Error("counts");
        return r.map(decode);
    });
    return inputs;
}
function replay60(templates,queries,meta,sha,decode){
    const [source,exam]=getInputs(templates,queries,meta,sha,decode,[60,164]);
    const bank=source.map(x=>features(x,true));
    if(bank.some(x=>!x))throw Error("inactive template");
    return sealRows(exam.map(x=>estimate(x,bank)),meta,sha);
}
if(typeof module!=="undefined"){
    module.exports={features,distances,nearest,even,seq,line,getInputs};
    if(require.main===module){
        const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
        const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
        const seal=JSON.parse(fs.readFileSync(path.join(__dirname,"sayroute_seal.json"),"utf8"));
        if(process.argv.length!==4)throw Error("provide only anonymous templates and anonymous queries");
        const [a,b]=process.argv.slice(2).map(p=>fs.readFileSync(p,"ascii"));
        console.log(JSON.stringify(replay60(a,b,seal,sha,x=>Buffer.from(x,"base64"))));
    }
}
