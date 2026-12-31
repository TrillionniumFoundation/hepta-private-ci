"use strict";
// Node.js standalone replay in tools/hcsn/grounded_stem_20261230 at 272b165b3c4ec6fd77a81193be93257aa5562b5c.
const P=require("./lifetime_model.cjs")();
const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch);
const A=require("./dogo_first.json"),B=require("./dogo_scores.json").domains;
const F=require("./progress_first.json");
const need=(x,m)=>{if(!x)throw Error(m)};
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const size=v=>v.reduce((s,r)=>s+r[0],0);
const U=4294967296;
function judge(q,r,v){
    const x=L.measure(q,v),y=L.measure(r,v);
    return x.every((s,h)=>s.nll<y[h].nll&&s.brier<y[h].brier&&s.ece<=y[h].ece);
}
// 16 complete panels. One identical observed prefix per pair, distinct synthetic user strings.
function witness(c,y){
    const ids=new Set();
    const turns=seq(512,i=>{
        const u=(c&4?"thanks ":"ok ")+"witness"+i;
        ids.add(u);
        const s=(c&2?"goodbye":"ok")+(c&1?"?":"");
        const group=[["U",u],["S",s]];
        if(y)group.push(["U","ok"]);
        const rows=P.project(group);
        need(rows.length===1&&rows[0].c===c&&rows[0].past===1&&rows[0].x===y&&rows[0].y===0,"prefix");
        return rows;
    });
    need(ids.size===512,"duplicates");
    return L.build(turns);
}
function fixed(){
    const cases=seq(8,c=>[witness(c,0),witness(c,1)]);
    let actions=0,plans=0,templates=0,minimum=[1,1],hardest=[];
    const panels={};
    for(const domain of Object.keys(F).sort()){
        const x=A[domain].train.state.position,old=L.table(x);
        let arms=[x,x,x],last=B[domain].by;
        panels[domain]=[];
        for(const step of F[domain].outcomes){
            // Freeze all new states before accessing the next window.
            arms=arms.map((v,j)=>L.merge(v,last,j));
            need(size(arms[2])<=65536,"capacity");
            const q=arms.map(w=>L.table(w));
            const adverse=seq(8,c=>q.map((prediction,j)=>{
                const p=old[4*c][0],r=prediction[4*c][0];
                need(r!==p,"no first-bin change");
                const y=+(r<p),v=cases[c][y];
                const before=L.measure(old,v)[0],after=L.measure(prediction,v)[0];
                const diff=[after.nll-before.nll,after.brier-before.brier];
                need(diff.every(z=>z>0),"rounded strict regression");
                for(let k=0;k<2;k++)if(diff[k]<minimum[k]){
                    minimum[k]=diff[k];hardest[k]=[domain,step.phase,c,j,p,r,y,...diff];
                }
                actions++;
                return y;
            }));
            // No cross-context terms in L.table. Any changed context can witness its own plan.
            for(let id=1;id<65536;id++){
                let c=0;while(!((id>>(2*c))&3))c++;
                const j=((id>>(2*c))&3)-1,y=adverse[c][j];
                const r=q[j][4*c][0],p=old[4*c][0];
                need((y===0&&r>p)||(y===1&&r<p),"adversary");
                plans++;
            }
            panels[domain].push({phase:step.phase,adverse});
            templates++;last=step.actual;
        }
    }
    return {templates,actions,plans,minimum,hardest,panels};
}
function run(){
    const cases=seq(8,c=>[witness(c,0),witness(c,1)]);
    let tested=0,covered=0,cap=0,negative=0,bothStrict=0;
    const minima=[Infinity,Infinity],hardest=[],byDomain={};
    for(const name of Object.keys(F).sort()){
        const start=A[name].train.state.position;
        let prefixes=[start],previous=B[name].by;
        byDomain[name]=[];
        for(const row of F[name].outcomes){
            let regressions=0;
            const children=[];
            // Local histories use base 4. 0 means no write, 1 reset, 2 half, 3 carry.
            for(const [code,parent] of prefixes.entries()){
                const old=L.table(parent);
                children.push(parent);
                for(let theta=0;theta<3;theta++){
                    const child=L.merge(parent,previous,theta),q=L.table(child);
                    cap=Math.max(cap,size(child));
                    children.push(child);
                    for(let c=0;c<8;c++){
                        const p=old[4*c][0],r=q[4*c][0],y=+(r<p);
                        need(p!==r,"tie");
                        const v=cases[c][y],[a,a3]=L.measure(old,v),[b,b3]=L.measure(q,v);
                        bothStrict+=+(b3.nll>a3.nll&&b3.brier>a3.brier);
                        const gaps=[b.nll-a.nll,b.brier-a.brier];
                        need(gaps.every(d=>d>0),"loss");
                        gaps.forEach((d,k)=>{
                            if(d<minima[k]){
                                minima[k]=d;
                                hardest[k]={name,phase:row.phase,code,theta,c,p,r,y,gaps};
                            }
                        });
                        regressions++;negative+=+(y===0);tested++;
                    }
                }
            }
            // In a mixed history each context has one of the local histories above.
            // Different contexts never enter the same probability. No global Cartesian loop.
            const count=(prefixes.length**8)*(4**8-1);
            covered+=count;
            byDomain[name].push({phase:row.phase,localHistories:prefixes.length,regressions,count});
            prefixes=children;previous=row.actual;
        }
    }
    need(tested===2520&&covered===5*(4**24-1)&&cap<=65536,"coverage");
    const separate=fixed();
    return {tested,covered,cap,negative,bothStrict,minima,hardest,byDomain,anchored:{
        templates:separate.templates,actions:separate.actions,plans:separate.plans,
        minimum:separate.minimum,hardest:separate.hardest}};
}
module.exports={P,L,A,B,F,need,seq,size,U,judge,witness,run};
if(require.main===module)console.log(JSON.stringify(run()));
