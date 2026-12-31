"use strict";
// Direct row/column, endpoint and prefix bounds for the committed two-band DTW.
// Caller supplies anonymous PCM only. No real consumer, model update or user action.
const {features,getInputs,line,nearest,even}=require("./sayroute_echo.cjs");
const GAP=.035,STEP=8,EPS=1e-9,WIDTH=27;
function ensure(b,msg){if(!b)throw Error(msg)}
function limits(matrix,stride,a,b){
    const n=a.length,m=b.length,r=new Float64Array(n+1),c=new Float64Array(m+1);
    r.fill(Infinity,0,n);c.fill(Infinity,0,m);
    for(let i=0;i<n;i++){
        const x=a[i]*stride;
        for(let j=0;j<m;j++){
            const v=matrix[x+b[j]];
            if(v<r[i])r[i]=v;
            if(v<c[j])c[j]=v;
        }
    }
    const last=matrix[a[n-1]*stride+b[m-1]],first=matrix[a[0]*stride+b[0]];
    const tail=n===1&&m===1?0:Math.min(n>1?last-r[n-1]:Infinity,m>1?last-c[m-1]:Infinity);
    for(let i=n-1;i>=0;i--)r[i]+=r[i+1];
    for(let j=m-1;j>=0;j--)c[j]+=c[j+1];
    const axis=GAP*Math.abs(n-m);
    const basic=(r[0]+c[0]+axis)/(n+m);
    const pinned=(2*first+r[1]+c[1]+axis+tail)/(n+m);
    ensure(pinned+EPS>=basic,"endpoint");
    return {r,c,basic,pinned};
}
function path(matrix,stride,a,b,limit,threshold){
    const n=a.length,m=b.length,end=threshold*(n+m);
    let prev=new Float64Array(m+1).fill(Infinity),curr=new Float64Array(m+1);
    prev[0]=0;
    for(let i=0;i<n;i++){
        curr[0]=Infinity;
        const q=a[i]*stride;
        for(let j=0;j<m;j++){
            const d=matrix[q+b[j]];
            curr[j+1]=Math.min(prev[j]+2*d,Math.min(prev[j+1],curr[j])+.035+d);
        }
        if(limit&&(i+1)%STEP===0&&i+1<n){
            let floor=Infinity;
            for(let j=1;j<=m;j++){
                const lb=curr[j]+limit.r[i+1]+limit.c[j]+GAP*Math.abs((n-1-i)-(m-j));
                floor=Math.min(floor,lb);
            }
            if(floor>end)return {value:Infinity,done:(i+1)*m};
        }
        let tmp=prev;prev=curr;curr=tmp;
    }
    return {value:prev[m]/(n+m),done:n*m};
}
function compare(test,ref,accelerate,log){
    const n=test.all.length,m=ref.all.length,vn=test.voiced.length,vm=ref.voiced.length;
    let optimum=Infinity,spectral=Infinity;
    const target=ref.scales[0],matrix=new Float64Array(n*m);
    // Start at unit scale. The branch-independent onset penalty is added once at the end.
    for(const k of [2,1,3,0,4]){
        const {mean,z,penalty}=test.scales[k];
        let sum=0;
        for(let j=0;j<WIDTH;j++)sum+=(mean[j]-target.mean[j])**2;
        spectral=Math.min(spectral,sum+penalty);
        for(let i=0,at=0;i<n;i++)for(let j=0;j<m;j++,at++){
            let d=0;
            for(let h=0;h<WIDTH;h++)d+=(z[i*WIDTH+h]-target.z[j*WIDTH+h])**2;
            matrix[at]=d/(1+.45*d);
        }
        const all=n*m,core=vn*vm;
        log.full+=all;log.voiced+=core;
        const bounded=accelerate&&optimum!==Infinity;
        const u=bounded?limits(matrix,m,test.all,ref.all):null;
        const v=bounded?limits(matrix,m,test.voiced,ref.voiced):null;
        const cap=3*(optimum+EPS-penalty);
        if(bounded){
            log.limitCells+=all+core;
            if(2*u.basic+v.basic>cap){log.basic+=all+core;continue}
            if(2*u.pinned+v.pinned>cap){log.pinned+=all+core;continue}
        }
        const f=path(matrix,m,test.all,ref.all,u,bounded?(cap-v.pinned)*.5:Infinity);
        log.done+=f.done;
        if(f.value===Infinity){log.fullPrefix+=all-f.done+core;continue}
        if(bounded&&2*f.value+v.pinned>cap){log.afterFull+=core;continue}
        const g=path(matrix,m,test.voiced,ref.voiced,v,bounded?cap-2*f.value:Infinity);
        log.done+=g.done;
        if(g.value===Infinity){log.voicePrefix+=core-g.done;continue}
        optimum=Math.min(optimum,(2*f.value+g.value)/3+penalty);
    }
    return [spectral,optimum+.12*(test.burst-ref.burst)**2];
}
function emptyLog(){
    return {full:0,voiced:0,limitCells:0,done:0,basic:0,pinned:0,fullPrefix:0,afterFull:0,voicePrefix:0};
}
function estimate(values){
    const nearestStatic=nearest(values.slice(0,60).map(t=>t[0])),dynamic=values.map(t=>t[1]);
    const a=nearest(dynamic.slice(0,60));
    const pool=count=>Array.from({length:14},(_,j)=>{
        const votes=Array.from({length:count},(_,i)=>{
            const first=j<10?20*i+2*j:120+8*i+2*(j-10);
            return Math.min(dynamic[first],dynamic[first+1]);
        }).sort((x,y)=>x-y);
        return even(((2*votes[0]+votes[1])/3)*16777216);
    });
    return [nearestStatic,a,pool(3),pool(6)];
}
function choices(e){
    if(e===null)return Array(8).fill(10);
    const pick=costs=>{
        const digits=costs.slice(0,10),d=nearest(digits);
        const [m,n]=digits.slice().sort((a,b)=>a-b),u=Math.min(...costs.slice(10));
        const go=m<=11408507&&965*n>1035*m;
        return [d,go?d:10,go&&965*u>1035*m?d:10];
    };
    const [s,d,u,v]=e,[a,b,c]=pick(u),[x,y,z]=pick(v);
    return [Math.trunc(s/2)%10,Math.trunc(d/2)%10,a,x,b,c,y,z];
}
function controls(){
    let count=0,raised=0,tight=0,start=0;
    for(let n=1;n<=3;n++)for(let m=1;m<=3;m++){
        const a=Array.from({length:n},(_,i)=>i),b=Array.from({length:m},(_,j)=>j);
        for(let id=0;id<2**(n*m);id++)for(const scale of [.01,.035,.25,1]){
            const x=Array.from({length:n*m},(_,j)=>scale*((id>>j)&1));
            const brute=(i,j)=>{
                if(i===n-1&&j===m-1)return 0;
                return Math.min(i+1<n?GAP+x[(i+1)*m+j]+brute(i+1,j):Infinity,
                                j+1<m?GAP+x[i*m+j+1]+brute(i,j+1):Infinity,
                                i+1<n&&j+1<m?2*x[(i+1)*m+j+1]+brute(i+1,j+1):Infinity);
            };
            const expected=(2*x[0]+brute(0,0))/(n+m),t=limits(x,m,a,b);
            const got=path(x,m,a,b,null,Infinity);
            ensure(Math.abs(got.value-expected)<EPS&&t.pinned<=expected+EPS,"enumeration");
            count++;start+=Number(Math.abs(t.basic-expected)<EPS);
            tight+=Number(Math.abs(t.pinned-expected)<EPS);
            raised+=Number(t.pinned>t.basic+EPS);
        }
    }
    let prefixes=0;
    for(let seed=1;seed<65;seed++){
        const n=14+(seed*3)%37,m=9+(seed*7)%29;
        const a=Array.from({length:n},(_,i)=>i),b=Array.from({length:m},(_,j)=>j);
        const x=Float64Array.from({length:n*m},(_,i)=>((i+17)*7919*seed%65537)/65537);
        const target=path(x,m,a,b,null,Infinity).value,t=limits(x,m,a,b);
        for(const cap of [0,target*.5,target-EPS,target+EPS,Infinity]){
            const got=path(x,m,a,b,t,cap).value;
            ensure(got===target||got===Infinity&&cap<target,"prefix test");
            prefixes++;
        }
    }
    return {count,raised,basicTight:start,pinnedTight:tight,prefixes};
}
function benchmark(rawCal,rawExam,meta,sha,decode,now){
    const began=now(),[cal,exam]=getInputs(rawCal,rawExam,meta,sha,decode,[168,108]);
    const bank=cal.map(b=>features(b,true)),test=exam.map(b=>features(b,false));
    ensure(bank.every(Boolean),"templates");
    const prepared=now(),active=test.filter(Boolean);
    for(const bounded of [false,true,true,false]){
        const stats=emptyLog();
        for(const x of active.slice(0,2))for(const r of bank)compare(x,r,bounded,stats);
    }
    const warmed=now();
    const reference=[],runs=[];
    for(const [index,bounded] of [false,true,true,false].entries()){
        const stats=emptyLog(),start=now();
        const vectors=test.map(x=>x&&bank.map(r=>compare(x,r,bounded,stats)));
        const end=now();
        if(index===0)reference.push(...vectors);
        else for(const [i,values] of vectors.entries())if(values){
            for(let j=0;j<values.length;j++){
                ensure(Object.is(values[j][0],reference[i][j][0])&&Object.is(values[j][1],reference[i][j][1]),
                       "changed distance");
            }
        }
        const evidence=vectors.map(v=>v&&estimate(v)),rows=evidence.map(choices);
        const p={signal:meta.queries.sha256,source:meta.files["saycomp_infer.py"],weights:meta.bank.sha256,
                 vm:meta.vm,heads:["static","nearest","balanced3","balanced6","pos3","veto3","pos6","veto6"],
                 rows,evidence,valid:active.length,comparisons:active.length*168,prior:meta.prior,
                 per_head:{static:60,nearest:60,balanced3:60,balanced6:120,pos3:60,veto3:84,pos6:120,veto6:168}};
        ensure(sha(line(p))===meta.prediction.sha256,"sealed prediction");
        const excluded=stats.basic+stats.pinned+stats.fullPrefix+stats.afterFull+stats.voicePrefix;
        ensure(stats.done+excluded===stats.full+stats.voiced,"accounting");
        runs.push({bounded,matchNs:end-start,...stats});
    }
    const times=b=>runs.filter(r=>r.bounded===b).map(r=>r.matchNs);
    const pairRatio=(a,b)=>(a[0]+a[1])/(b[0]+b[1]);
    return {frozen:meta.prediction.sha256,pairs:active.length*bank.length,controls:controls(),
            setupNs:prepared-began,warmupNs:warmed-prepared,runs,
            boundedOverOriginal:pairRatio(times(true),times(false))};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    if(process.argv[2]==="--selftest")console.log(JSON.stringify(controls()));
    else{
        ensure(process.argv.length===4,"use templates queries");
        const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
        const meta=JSON.parse(fs.readFileSync(path.join(__dirname,"saycomp_seal.json"),"utf8"));
        const [u,v]=process.argv.slice(2).map(k=>fs.readFileSync(k,"ascii"));
        const t=process.hrtime.bigint();
        console.log(JSON.stringify(benchmark(u,v,meta,sha,x=>Buffer.from(x,"base64"),
                                             ()=>Number(process.hrtime.bigint()-t))));
    }
}
