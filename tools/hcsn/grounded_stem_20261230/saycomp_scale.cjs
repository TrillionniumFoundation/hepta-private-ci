"use strict";
// Fixed-shape scalar row workspace. No labels and no access to consumer authority.
const {features,distances,getInputs,line,nearest}=require("./sayroute_echo.cjs");
const {action,vote}=require("./saycomp_echo.cjs");
const F=27,arms=["A","B","C","C","B","A"];
function need(ok,why){if(!ok)throw Error(why)}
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
function match(x,y,space,keep){
    const ref=y.scales[0],energy=[];
    for(const {mean,penalty} of x.scales){
        let v=0;
        for(let j=0;j<F;j++)v+=(mean[j]-ref.mean[j])**2;
        energy.push(v+penalty);
    }
    const order=[0,1,2,3,4].sort((a,b)=>energy[a]-energy[b]||a-b);
    let full=Infinity,winners=0,chosen=0;
    for(let j=0;j<keep;j++){
        const k=order[j],{z,penalty}=x.scales[k];
        chosen|=1<<k;
        const v=pathBoth(x,y,z,ref.z,space)+penalty;
        if(v<full){full=v;winners=1<<k}
        else if(v===full)winners|=1<<k;
    }
    return [energy[order[0]],full+.12*(x.burst-y.burst)**2,winners,chosen];
}
function vectors(test,bank,space,arm){
    if(arm==="A")return test.map(x=>x&&bank.map(y=>distances(x,y)));
    const n=arm==="B"?5:3;
    return test.map(x=>x&&bank.map(y=>match(x,y,space,n)));
}
function proposal(v){
    if(!v)return null;
    const dynamic=v.map(pair=>pair[1]);
    return [nearest(v.slice(0,60).map(pair=>pair[0])),nearest(dynamic.slice(0,60)),vote(dynamic,3),vote(dynamic,6)];
}
function simulate(){
    let checked=0,omissions=0,allPairs=0;
    const fixture=(sz,seed,sizes)=>{
        const all=Array.from({length:sz},(_,i)=>i);
        const voiced=all.filter(i=>(i+seed)%4>=2);
        function synth(k){
            const mean=new Float64Array(F),z=new Float64Array(F*sz);
            for(let p=0;p<z.length;p++){
                z[p]=seed?((p*379+seed*83+k*17+(p+seed)*(k+2))%511-255)/512:0;
                mean[p%F]+=z[p]/sz;
            }
            return {z,mean,penalty:.005*Math.abs(k-2)};
        }
        return {all,voiced:voiced.length?voiced:all,scales:sizes.map(synth),burst:Math.sin(seed)};
    };
    const bank=Array.from({length:9},(_,s)=>fixture(1+3*s,s,[2])),w=workspace(bank);
    for(let t=0;t<24;t++){
        const x=fixture(1+(t*7)%29,t,[0,1,2,3,4]);
        for(const y of bank){
            const [s,f]=distances(x,y),b=match(x,y,w,5),c=match(x,y,w,3);
            need(Object.is(s,b[0])&&Object.is(f,b[1])&&Object.is(c[0],s)&&c[1]>=f,"synthetic");
            const missed=!(b[2]&c[3]);
            need(missed||Object.is(c[1],f),"included optimum");
            checked++;
            omissions+=Number(missed);
            allPairs+=Number(c[1]!==f);
        }
    }
    return {checked,omissions,changed:allPairs};
}
function kernel(rawCal,rawExam,meta,sha,decode,clock){
    const t=clock(),[cal,exam]=getInputs(rawCal,rawExam,meta,sha,decode,[168,108]);
    const bank=cal.map(v=>features(v,true)),test=exam.map(v=>features(v,false));
    need(bank.every(Boolean)&&test.every(Boolean),"source not active");
    const space=workspace(bank);
    const length=(xs,k)=>xs.reduce((s,x)=>s+x[k].length,0);
    const perBand=k=>length(bank,k)*length(test,k);
    const full=perBand("all"),voiced=perBand("voiced");
    const pairs=bank.length*test.length;
    const built=clock();
    for(const arm of arms)vectors(test.slice(0,2),bank,space,arm);
    const hot=clock();
    const runs=[],ref={},trials={};
    let missing=0,changed=0,largest=0,squares=0;
    const missedByIndex=Array(5).fill(0),chosenByIndex=Array(5).fill(0),bestByIndex=Array(5).fill(0);
    for(const arm of arms){
        const start=clock();
        const v=vectors(test,bank,space,arm);
        const end=clock(),first=!ref[arm];
        if(first)ref[arm]=v;
        const evidence=v.map(proposal),rows=evidence.map(action);
        const heads=["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"];
        const stamp=sha(line(evidence));
        if(arm!=="C"){
            const p={signal:meta.queries.sha256,source:meta.files["saycomp_infer.py"],weights:meta.bank.sha256,
                     vm:meta.vm,heads,rows,evidence,valid:test.length,comparisons:pairs,prior:meta.prior,
                     per_head:{static:60,nearest:60,balanced3:60,balanced6:120,pos3:60,veto3:84,pos6:120,veto6:168}};
            need(sha(line(p))===meta.prediction.sha256,"exact reconstruction");
        }
        if(first)trials[arm]={evidence,rows,stamp};
        need(stamp===trials[arm].stamp,"repeat evidence");
        const K=arm==="C"?3:5;
        runs.push({arm,matchNs:end-start,full:full*K,voiced:voiced*K,pairs,means:5*pairs,stamp});
        for(const [i,values] of v.entries())for(const [j,actual] of values.entries()){
            const a=ref.A[i][j],repeat=ref[arm][i][j];
            need(actual.every((z,k)=>Object.is(z,repeat[k])),"repeat result");
            need(Object.is(actual[0],a[0]),"changed static");
            if(arm!=="C")need(Object.is(actual[1],a[1]),"exact match");
            else if(first){
                const b=ref.B[i][j],omitted=!(b[2]&actual[3]);
                const error=actual[1]-a[1];
                need(error>=0&&(omitted||error===0),"monotone subset");
                missing+=Number(omitted);changed+=Number(error!==0);
                largest=Math.max(largest,error);squares+=error*error;
                for(let k=0;k<5;k++){
                    const win=!!(b[2]&(1<<k));
                    chosenByIndex[k]+=Number(!!(actual[3]&(1<<k)));
                    bestByIndex[k]+=Number(win);
                    missedByIndex[k]+=Number(win&&omitted);
                }
            }
        }
    }
    const total=k=>runs.filter(r=>r.arm===k).reduce((s,r)=>s+r.matchNs,0);
    const metrics={missing,changed,largest,rmse:Math.sqrt(squares/pairs),missedByIndex,chosenByIndex,bestByIndex};
    need(chosenByIndex.reduce((a,b)=>a+b)===3*pairs,"selected");
    return {anchor:meta.prediction.sha256,setupNs:built-t,warmupNs:hot-built,workspaceBytes:space.bytes,
            pairs,scales:[.88,.94,1,1.06,1.12],runs,metrics,
            BoverA:total("B")/total("A"),CoverA:total("C")/total("A"),CoverB:total("C")/total("B"),
            alternative:trials.C.evidence};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    if(process.argv[2]==="--selftest")console.log(JSON.stringify(simulate()));
    else{
        need(process.argv.length===4,"use templates queries");
        const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
        const meta=JSON.parse(fs.readFileSync(path.join(__dirname,"saycomp_seal.json"),"utf8"));
        const [a,b]=process.argv.slice(2).map(p=>fs.readFileSync(p,"ascii"));
        const base=process.hrtime.bigint();
        const out=kernel(a,b,meta,sha,x=>Buffer.from(x,"base64"),()=>Number(process.hrtime.bigint()-base));
        console.log(JSON.stringify(out));
    }
}
