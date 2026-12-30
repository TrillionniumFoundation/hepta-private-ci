"use strict";
const A=require("./revision_join.cjs"), M=require("./predictor_revision.cjs");
const {need,eq,digest,seq,zero,L}=M;
const X=require("./dogo_physical.json"),G=require("./dogo_native.json");
const F=require("./lifetime_results.json"),R=require("./dogo_first.json");
const Y=require("./dogo_scores.json"),mix=require("./lifetime_mix.cjs")(L,F.patch);
const sum=v=>v.reduce((a,b)=>a+b,0);
const counts=x=>seq(4,b=>seq(8,c=>{
    const [n,s,f]=x[4*c+b];
    return [n-s,s-f,f];
}).flat()).flat();
const input=(s,t,id=1)=>[{state:digest(s),domain:s.domain,prefix:digest(t),id,complete:true},
                         {id,prefix:t,complete:true}];
function replace(v,i,x){const a=v.slice();a[i]=x;return a}
function wrongDonor(s,v){
    const [a,d]=L.view(s.state.old,v[4],0);
    const [f]=L.view(s.state.old,v[4],1);
    return [...v.slice(0,5),a,f,d,...v.slice(8)];
}
function metrics(by,values,h){
    let n=0,ll=0,bs=0,wrong=0,bins=zero(10);
    for(let i=0;i<32;i++){
        const p=values[i][h]/4294967296,[z,x,y]=by[i],w=h?y:x;
        need(p>0&&p<1,"log");
        ll-=w*Math.log(p)+(z-w)*Math.log1p(-p);
        bs+=w*(1-p)**2+(z-w)*p**2;
        wrong+=p>=.5?z-w:w;
        n+=z;
        bins[Math.floor(10*p)]+=z*p-w;
    }
    return {n,nll:ll/n,brier:bs/n,error:wrong/n,ece:sum(bins.map(Math.abs))/n};
}
function qualify(name,out,round){
    const g=v=>round?+v.toFixed(12):v;
    return !R[name].overlap&&out.every((v,h)=>["prior","global","transfer"].every(k=>{
        const a=R[name].metrics[k][h];
        return g(v.nll)<a.nll&&g(v.brier)<a.brier&&g(v.ece)<=a.ece;
    }));
}
function assess(name,state){
    const {by,output}=Y.domains[name],first=R[name],train=first.train.state;
    const q=[],bad=[],vects=[],alias=[],local=[];
    need(eq(counts(train.position),state.state.extra),"coordinates");
    let altered=0,weighted=0,changed=0,retained=0;
    for(let c=0;c<8;c++)for(let b=0;b<4;b++){
        const i=4*c+b,t=[1,2,5,8][b],v=A.packet(state,c,t);
        const prefix=seq(t-1,()=>[0,2]).flat().concat([c>>2,2+(c&3)]);
        need(eq(A.proposal(state,...input(state,prefix)),v),"prefix");
        const row=M.localStats(state.state,c,t),z=train.context[c],a=train.position[i];
        need(eq(row,[1,2].map(h=>[z[h],z[0],a[h],a[0]])),"statistics");
        const result=A.point(v),protectedQ=A.protect(result);
        const direct=mix.forecast(train,c,t);
        for(let h=0;h<2;h++){
            const p=result[3+2*h]/result[2];
            need(Math.abs(direct[h][7]-p)<1e-15,"floating reference");
            need(result[4+2*h]===G.q32[name][i][h],"HIA");
            changed+=+(protectedQ[h]!==result[4+2*h]);
        }
        const wrong=wrongDonor(state,v),badQ=A.scoreable(wrong);
        const d=badQ.filter((x,h)=>x!==protectedQ[h]).length;
        altered+=d;weighted+=by[i][0]*d;
        retained+=!d;
        q.push(protectedQ);bad.push(badQ);vects.push(v);alias.push(wrong);local.push(row);
    }
    const reference=[0,1].map(h=>metrics(by,q,h)),misuse=[0,1].map(h=>metrics(by,bad,h));
    for(let h=0;h<2;h++)for(const k in reference[h])
        need(Math.abs(reference[h][k]-output[h][k])<=1e-14,"published score");
    const raw=qualify(name,reference,false),rounded=qualify(name,reference,true);
    need(raw===Y.domains[name].qualifies&&raw===rounded,"gate");
    return {vects,alias,summary:{events:first.events,local:sum(state.state.extra),q32:digest(q),retained,
        changedByGuard:changed,changedByLiveDonor:altered,weighted,originalGate:raw,roundedGate:rounded,
        misuseGate:qualify(name,misuse,true),original:reference,misuse}};
}
function controls(){
    const errors=[];
    const fail=(name,code,f)=>{
        try{f()}catch(e){need(e.message===code,name+" "+e.message);errors.push(name);return}
        throw Error("no rejection "+name);
    };
    const D=X.donor.map(v=>v.slice()),patch=F.patch.slice();
    const build=x=>A.freeze("case",D,x,patch);
    const zeroState=build(zero(96)),h=[0,0,2,2,0,1,4,4];
    const labels=L.project([["U","yes"],["U","ok"],["S","ok"],["S","ok"],
                 ["U","ok"],["U","thanks"],["S","goodbye"],["S","goodbye"]]);
    const actual=M.closed(h);
    need(eq(labels.map(r=>[r.c,r.past,r.x,r.y]),actual.map(r=>[r.c,r.past,+(r.future>=1),+(r.future>=3)])),"runs");
    const trial=input(zeroState,h),s=A.advance(zeroState,...trial);
    const verified=mix.close(mix.blank(),labels).state;
    need(eq(counts(verified.position),s.state.extra)&&sum(s.state.extra)===4,"increment");
    const observer=[0,0,2],args=input(s,observer,2);
    const [ticket,request]=args,doc=A.proposal(s,...args);
    const missing=replace(doc,3,0),flat=replace(doc,3,2);
    const swap=[...doc.slice(0,8),...A.packet(s,6,2).slice(8)];
    const wrong=wrongDonor(s,doc);
    for(const [k,payload] of [["retagged row",swap],["missing age",missing],["U messages as runs",flat],["live donor",wrong]]){
        A.point(payload);
        fail(k,"payload",()=>A.proposal(s,ticket,{...request,supplied:payload}));
    }
    fail("no past anchor","prefix",()=>A.proposal(s,ticket,{...request,prefix:[2]}));
    fail("wrong domain","snapshot",()=>A.proposal(s,{...ticket,domain:"case2"},request));
    fail("old epoch","snapshot",()=>A.proposal(s,{...ticket,state:digest(zeroState)},request));
    fail("close twice","replay",()=>A.advance(s,...input(s,h)));
    fail("no closure","closure",()=>A.advance(s,{...ticket,complete:false},request));
    fail("ends with user","not-S",()=>A.proposal(s,...input(s,[2,0],3)));
    fail("tag only","tag",()=>A.point(replace(doc,4,1)));
    fail("fake return","execution",()=>A.read(s,ticket,request,{status:"trapped"}));
    fail("zero modified before checking","floor",()=>A.protect(replace(A.point(doc),4,0)));
    fail("live as snapshot","immutable",()=>A.packet({...s,donor:s.state.old},0,1));
    const badDigits=D.map(r=>r.slice());
    badDigits[0][2]+=13;badDigits[0][3]--;
    fail("noncanonical carry","donor",()=>A.freeze("case",badDigits,s.state.extra,patch));
    const copy=digest(s);D[0][2]=0;D[0][0]=0;patch[0]=0;
    need(digest(s)===copy&&Object.isFrozen(s.prior)&&Object.isFrozen(s.donor)&&s.donor===zeroState.donor&&
         s.prior===zeroState.prior&&eq(A.proposal(s,...args),doc),"donor drift");
    let w=zero(96);w[0]=65536;w[91]=1;
    fail("per-context but over global","global-cap",()=>A.freeze("case",X.donor,w,F.patch));
    w=zero(96);w[18]=64753;
    fail("old capacity","counts",()=>A.freeze("case",X.donor,w,F.patch));
    const tooBig=zero(32);tooBig[0]=tooBig[1]=tooBig[16]=tooBig[17]=65536;
    const full=seq(16,i=>M.input(tooBig,0).slice(5+12*i,17+12*i));
    fail("legacy denominator","donor-cap",()=>A.freeze("case",full,zero(96),tooBig));
    const over=[...doc.slice(0,8),...Array(12).fill(65536)];
    fail("untrusted sum","row-cap",()=>A.point(over));
    const example=[["U","thanks"],...seq(63,()=>["S","goodbye"])];
    const one=mix.close(mix.blank(),L.project(example)).state;
    need(one.events===63&&eq(one.position[24],[63,0,0]),"reachable");
    const proof=counts(one.position).map(n=>n*1024);
    const edge=n=>A.packet(A.freeze("case",X.donor,replace(proof,18,n),F.patch),6,1);
    const boundary=[edge(64312),edge(64313),edge(64512)];
    const extreme=[1,1,0,1,6,1,1,65548,65536,...zero(11)];
    const max=[0,0,0,1,0,65547,65547,65548,0,0,65536,...zero(9)];
    const [ageTicket,ageRequest]=input(s,h,3);
    const age=A.proposal(s,ageTicket,ageRequest),reset=replace(age,3,0);
    fail("lost age bucket","payload",()=>A.proposal(s,ageTicket,{...ageRequest,supplied:reset}));
    need(!eq(A.scoreable(age),A.scoreable(reset)),"age witness");
    const testVectors=[doc,missing,flat,swap,wrong,...boundary,extreme,max,age,reset];
    const rejected=[over,replace(doc,4,1),replace(doc,3,-1),replace(doc,7,131084)];
    const values=testVectors.map(v=>{
        const result=A.point(v),safe=A.protect(result);
        need(safe[0]>=safe[1]&&safe[1]>0&&safe[0]<4294967296,"order");
        for(let i=0;i<2;i++){
            const r=BigInt(safe[i])*BigInt(result[2])-(BigInt(result[3+2*i])<<32n);
            need((r<0n?-r:r)<BigInt(result[2]),"strict error");
        }
        return {result,safe};
    });
    need(eq(values.slice(5,8).map(t=>t.result[6]),[1,0,0]),"c6 boundary");
    const lower=[0,1].map(h=>seq(8,c=>{
        const [a,d]=L.view(F.patch,c,h);
        return Number(((384n*BigInt(a))<<32n)/(BigInt(d)*65552n*65560n));
    }));
    need(lower.flat().filter(n=>n===0).length===1&&lower[1][6]===0,"donor bounds");
    return {testVectors,rejected,summary:{errors,labels:actual,values,lower}};
}
// Reconstruct the old exercise's boundary inputs from source. The old receipt
// contains their aggregate counters only, never individual stress outputs.
function priorExercise(original){
    const stress=[],zeros=[];
    for(let j=0;j<12;j++)for(let past of [0,1,2,4,5,7,8,2147483647]){
        const row=zero(12);row[j]=65536;
        const v=[0,0,0,past,0,65547,1,65548,...row],out=A.point(v);
        if(out[4]===0||out[6]===0)zeros.push([j,past,out[4],out[6]]);
        stress.push(v);
    }
    const base=[0,0,0,0,0,8,3,12,...zero(12)];
    const invalid=[[0,2],[1,-1],[3,-1],[4,1],[5,12],[6,9],[7,0],[8,65537],[19,-1]]
        .map(([i,x])=>replace(base,i,x));
    invalid.push([...base.slice(0,8),...Array(12).fill(65536)],
                 [...base.slice(0,8),65536,1,...zero(10)]);
    const valid=original.map(v=>replace(v,3,v[3]===1?0:v[3])).concat(stress);
    const z=require("./revision_join_graph.cjs").replay({valid,invalid});
    need(z.graph===G.graph&&z.successful_steps===G.stats.steps&&z.rejected===G.stats.rejections&&
         valid.length===G.stats.successes&&zeros.length===16,"legacy boundary");
    return {sourceBased:true,storedStressRows:0,stressCases:stress.length,zeros,reconstructed:z};
}
function run(){
    const names=Object.keys(R).sort();
    need(names.length===5&&eq(names,Object.keys(X.siblings).sort())&&eq(names,Object.keys(G.q32).sort())&&
         eq(names,Object.keys(Y.domains).sort())&&G.graph===A.GRAPH,"scope");
    const groups={},original=[],misuse=[];
    for(const name of names){
        const state=A.freeze(name,X.donor,X.siblings[name].counts,F.patch);
        const one=assess(name,state);
        groups[name]=one.summary;
        original.push(...one.vects);misuse.push(...one.alias);
    }
    const c=controls(),all=[...original,...misuse,...c.testVectors];
    const trace=all.map(v=>{const r=A.point(v);return [v,r,A.protect(r)]});
    for(const v of c.rejected)trace.push([v,"bounds"]);
    const vectors={valid:all,invalid:c.rejected};
    const total=k=>sum(names.map(n=>groups[n][k]));
    const scalar=require("./revision_join_graph.cjs").replay(vectors);
    need(scalar.trace===digest(trace)&&scalar.rejected===4,"scalar transcript");
    return {vectors,result:{groups,controls:c.summary,scalar,priorExercise:priorExercise(original),valid:all.length,invalid:c.rejected.length,
        fixture:digest(vectors),trace:digest(trace),events:total("events"),
        changedByLiveDonor:total("changedByLiveDonor"),weighted:total("weighted"),
        changedByGuard:total("changedByGuard"),actualVM:false,qualification:false}};
}
module.exports={run};
if(require.main===module){
    const a=run(),f=process.argv[2]==="--fixtures";
    process.stdout.write(JSON.stringify(f?a.vectors:a.result,null,f?0:2)+"\n");
}
