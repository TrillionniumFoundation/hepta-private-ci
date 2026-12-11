"use strict";
// Conditional token field. All fitting, selection and loss routines use natural logs.
const V=50304, orders=[0,1,2,3,4,16], phases=["cal","easyB","easyC","hardB","hardC"];
const need=(v,msg)=>{if(!v)throw Error(msg)};
const mean=xs=>{need(xs.length>0,"empty");return xs.reduce((a,b)=>a+b,0)/xs.length};
const sum=xs=>xs.reduce((a,b)=>a+b,0);
const unique=a=>[...new Set(a)];
const by=(a,key)=>{const m=new Map();for(const x of a){const k=key(x);if(!m.has(k))m.set(k,[]);m.get(k).push(x);}return m;};
function samples(data,meta) {
    need(data.length===meta.length,"file count");
    return data.flatMap((rows,i)=>{
        need(rows.length===24,"rows");
        return rows.map((r,j)=>{
            need(r.length===17&&r.every(x=>Number.isInteger(x)&&x>=0&&x<V),"input row");
            const {source,project,fold}=meta[i];
            return {source,project,fold,domain:j<12?"code":"doc",x:r.slice(0,16),y:r[16]};
        });
    });
}
function key(x,k) {return k?x.slice(-k).join(","):"";}
function add(m,c,y,n) {
    if(!m.has(c))m.set(c,{N:0,t:new Map()});
    const h=m.get(c);h.N+=n;h.t.set(y,(h.t.get(y)||0)+n);
}
function counts(rows) {
    const m=new Map();
    for(const {x,y} of rows)for(const k of orders)add(m,key(x,k),y,1);
    return m;
}
function summarize(m,x,y) {
    const c=orders.map(k=>m.get(key(x,k)));
    return {stats:c.map(h=>h?[h.N,h.t.size,h.t.get(y)||0]:[0,0,0]),
        copy:x.filter(z=>z===y).length/16};
}
// This evaluates a queried coordinate of the normalized distribution.
function prob({stats,copy},cfg) {
    const {mass,order,lambda,rho}=cfg;
    let v=(stats[0][2]+mass/V)/(stats[0][0]+mass);
    for(let k=1;k<=order;k++) {
        const [n,u,c]=stats[k];if(!n)break;
        const a=u*lambda;v=(c+a*v)/(n+a);
    }
    return v*(1-rho)+copy*rho;
}
const score=(features,cfg)=>-Math.log(prob(features,cfg));
function grid() {
    const all=[];
    for(const mass of [128,512,2048,8192]) {
        all.push({mass,order:0,lambda:1,rho:0});
        for(const order of [1,2,4])for(const lambda of [.25,1,4,16])
          for(const rho of [0,.01,.03,.1,.25])all.push({mass,order,lambda,rho});
    }
    return all;
}
function fit(cal) {
    const grouped=by(cal,r=>r.project);
    need(grouped.size===9&&cal.length===4656,"calibration");
    for(const rows of grouped.values())need(unique(rows.map(z=>z.fold)).length===1,"overlap");
    const valid=[];
    for(let fold=0;fold<3;fold++) {
        const train=cal.filter(r=>r.fold!==fold), m=counts(train);
        const test=by(cal.filter(r=>r.fold===fold),r=>r.project);
        need(test.size===3,"fold size");
        for(const [project,rows] of test)valid.push({project,rows:rows.map(r=>summarize(m,r.x,r.y))});
    }
    const candidates=grid().map(cfg=>({cfg,risk:mean(valid.map(({rows})=>mean(rows.map(z=>score(z,cfg)))))}));
    const choose=f=>candidates.filter(z=>f(z.cfg)).reduce((x,y)=>x.risk<=y.risk?x:y);
    const winners={unigram:choose(c=>c.order===0),bigram:choose(c=>c.order===1&&!c.rho),
        suffix:choose(c=>c.order>0&&!c.rho),primary:choose(c=>c.order>0)};
    return {folds:valid.map(g=>[g.project,g.rows.length]),candidates:candidates.length,winners};
}
if(typeof module!=="undefined")module.exports={V,orders,phases,need,mean,sum,unique,by,samples,key,add,counts,summarize,prob,score,grid,fit};
