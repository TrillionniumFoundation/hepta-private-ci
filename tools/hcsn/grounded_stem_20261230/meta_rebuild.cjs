'use strict';
// Input: the NEUTRAL mother only. Rebuild every proposal in F32 and compare full bytes.
const A=require('node:assert/strict'),fs=require('node:fs'),hash=require('node:crypto');
const {L,init,pack,teach,propose}=require('./meta_choice.cjs');
const ja=require('./meta_ja_counts.json').modes,final=require('./meta_ja_q.cjs');
const first=require('./progress_first.json'),data=require('./progress_select_counts.json');
const feed=require('./dogo_scores.json').domains;
const file=require('./meta_physical.json');
const fields=1017,step=1024,start=3182592;
const sum=b=>hash.createHash('sha256').update(b).digest('hex');
const arms=['carry','hold','half','reset','meta'];
function verify(buf,m){
    A.equal(require('node:os').endianness(),'LE');
    A.equal(buf.byteLength,4*100824092);
    A.equal(sum(buf),'3eaf9fd77075064e750f1c65c99cc2fa3590f521cdc6a18f5611b02b7da4b0d1');
    A.equal(m.mother,sum(buf));
    A.equal(m.old,require('./joint_physical.json').full);
    A.equal(m.rounds.length,6);
    const b=new Float32Array(buf.buffer,buf.byteOffset,buf.byteLength/4);
    // The transposed decoded truth is a row-major signed-i64 matrix.
    const x=new Int32Array(fields*fields*2);
    for(let i=0;i<fields;i++)for(let j=0;j<fields;j++){
        let t=b[start+j*step+7+i];
        A(Number.isInteger(t)&&Math.abs(t)<=12);
        x[2*(i*fields+j)]=t;
        x[2*(i*fields+j)+1]=t<0?-1:0;
    }
    const ref=Buffer.from(x.buffer);
    let count=0,mutations=0;
    function put(i,j,z){
        A(i>=0&&i<fields&&j>=0&&j<fields&&Number.isInteger(z)&&z>=0&&z<=12);
        const p=start+j*step+7+i;
        count+=Number(b[p]!==z);
        b[p]=z;
        x[2*(i*fields+j)]=z;
        x[2*(i*fields+j)+1]=0;
    }
    const all={};
    for(const [i,k] of Object.keys(data).sort().entries()){
        const d=data[k];
        all[k]={lo:176+96*i,w:32*i,state:d.initial,f:feed[k].by,policy:init(),
            v:first[k].outcomes.map(u=>u.actual).concat(d.windows.map(u=>u.full))};
    }
    for(const [i,name] of Object.keys(ja).sort().entries()){
        const k='jp'+name,d=ja[name].map(t=>t.full);
        all[k]={lo:656+96*i,w:160+32*i,state:d[0],f:d[1],policy:init(),v:d.slice(2,5),tail:d[5]};
    }
    function install(k,state,policy){
        const a=all[k];
        L.vector(state).forEach((z,i)=>put(a.lo+Math.floor(i/5),29+i%5,z));
        pack(policy).flat().forEach((z,i)=>put(a.w+Math.floor(i/2),i%2,z));
    }
    for(const [k,a] of Object.entries(all)){
        A.deepEqual(m.lanes[k],[a.lo,a.w]);
        install(k,a.state,a.policy);
    }
    A.equal(sum(buf),m.extended);
    A.equal(sum(ref),m.inputs);
    let last=m.extended,checks=0,policies=0,main=0,outcomes=0,choices=0;
    const pins=new Set([last]);
    for(const [t,r] of m.rounds.entries()){
        A.equal(r.start,last); A.equal(r.drift,0); A(r.error>=0&&r.error<.25);
        const keys=Object.keys(all).filter(k=>!all[k].tail||t<4);
        A.deepEqual(Object.keys(r.results).sort(),keys.slice().sort());
        A.deepEqual(Object.keys(r.trials).sort(),arms.slice().sort());
        A.equal(r.stats.successes,96+32*5*keys.length);
        A.equal(r.stats.rejections,11);
        A.equal(r.graph,require('./dogo_native.json').graph);
        for(const name of arms){
            count=0;
            for(const k of keys){
                const a=all[k],y=propose(a.state,a.f,a.policy,name);
                install(k,y.next,a.policy);
            }
            const o=r.trials[name];
            A.equal(o.hash,sum(buf));
            A.equal(o.fields,sum(ref));
            A.equal(o.writes,count);
            if(name==='hold')A.equal(o.reuse,true);
            else {A.equal(o.cross,0);A(o.error>=0&&o.error<.25)}
            checks++;pins.add(o.hash);
            for(const k of keys)install(k,all[k].state,all[k].policy);
        }
        count=0;
        for(const k of keys){
            const a=all[k],z=propose(a.state,a.f,a.policy);
            const measured={choice:z.pick,q:z.q,prior:a.policy,edits:z.delta};
            main+=z.delta;
            choices+=z.pick.filter(j=>j!==0).length;
            if(t<a.v.length){
                const {after,votes}=teach(a.state,a.f,a.policy,a.v[t]);
                const prior=pack(a.policy).flat();
                const n=pack(after).flat().filter((u,j)=>u!==prior[j]).length;
                Object.assign(measured,{after,votes,policy_edits:n});policies+=n;
                a.policy=after;
                a.f=a.tail&&t===2?L.merge(a.v[t],a.tail,2):a.v[t];
                outcomes+=a.v[t].reduce((n,row)=>n+row[0],0);
            }else A.deepEqual(z.q,final[k.slice(2)+'_meta']);
            A.deepEqual(measured,r.results[k]);
            a.state=z.next;
            install(k,a.state,a.policy);
        }
        A.equal(r.writes,count);mutations+=count;
        A.equal(r.fields,sum(ref));
        last=sum(buf);pins.add(last);
        A.equal(last,r.final);checks++;
    }
    A.equal(mutations,main+policies);
    return {checks,unique:pins.size,main,policies,mutations,choices,outcomesIncludingAblations:outcomes,final:last};
}
module.exports=verify;
if(require.main===module)console.log(JSON.stringify(verify(fs.readFileSync(0),file)));
