"use strict";
// Nested binary forecasts, two scoring rules and three path priors. No files or corpora.
const U=4294967296;
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)),sum=x=>x.reduce((a,b)=>a+b,0);
const need=(x,k)=>{if(!x)throw Error(k)};
const each=(x,n,f)=>Array.isArray(x)&&x.length===n&&seq(n,i=>f(x[i],i)).every(Boolean);
const legal=q=>each(q,32,r=>each(r,2,x=>Number.isInteger(x)&&x>0&&x<U)&&r[0]>=r[1]);
const zero=n=>seq(n,()=>0);
function init(){
    return seq(2,h=>seq(2,k=>seq(3,l=>({
        h,k,l,mass:[1/8,1/16,1/16][l],rows:seq([0,1,8][l],()=>[.25,.25,.25,.25])
    })))).flat(2);
}
function mix(state,c){
    const weights=seq(2,()=>seq(2,()=>zero(4))),total=sum(state.map(r=>r.mass));
    need(Number.isFinite(total)&&total>0,"mass");
    for(const t of state){
        const q=t.l?t.rows[t.l===1?0:c]:[1,0,0,0];
        q.forEach((p,i)=>weights[t.h][t.k][i]+=p*t.mass/total);
    }
    return weights;
}
// For a proposed Q32 forecast, evaluate both binary outcomes without reading a label.
function choose(rows,weights){
    let evaluations=0;
    const potential=(h,q)=>{
        const p=q/U;
        let a=0,b=0;
        evaluations++;
        for(let i=0;i<4;i++){
            const r=rows[i][h]/U,n=weights[h][0][i],s=weights[h][1][i];
            a+=n*(1-r)/(1-p)+s*Math.exp(2*(p*p-r*r));
            b+=n*r/p+s*Math.exp(2*((1-p)**2-(1-r)**2));
        }
        return [a,b];
    };
    function root(hs){
        const support=hs.flatMap(h=>rows.map(row=>row[h]));
        let lo=Math.min(...support),hi=Math.max(...support);
        while(lo<hi){
            const m=Math.floor((lo+hi)/2);
            let d=0;
            for(const h of hs){const [a,b]=potential(h,m);d+=b-a}
            if(d>0)lo=m+1;else hi=m;
        }
        return lo;
    }
    let p=root([0]),q=root([1]),crossed=p<q;
    if(crossed)p=q=root([0,1]);
    const [a,b]=potential(0,p),[c,d]=potential(1,q);
    const valid=[a+c,b+c,b+d],max=Math.max(...valid);
    const epsilon=Math.max(0,Math.log(max));
    const rounding=Math.max(4/U,Math.log1p(1/Math.min(p,q,U-p,U-q)));
    need(Number.isFinite(max)&&epsilon<=rounding+1e-12,"grid");
    return {q:[p,q],crossed,evaluations,epsilon,rounding,valid,excluded:a+d};
}
function losses(table,panel){
    const n=sum(panel.map(r=>r[0]));
    return seq(2,h=>seq(2,k=>seq(8,c=>{
        let s=0;
        for(let j=4*c;j<4*c+4;j++){
            const p=table[j][h]/U,m=panel[j][0],x=panel[j][h+1];
            s+=k?x*(1-p)**2+(m-x)*p*p:-x*Math.log(p)-(m-x)*Math.log1p(-p);
        }
        return s/n;
    })));
}
function posterior(t,d){
    const v=t.l===2?d:[seq(4,i=>sum(d.map(r=>r[i])))];
    const eta=t.k+1;
    if(t.l===0)return {...t,mass:t.mass*Math.exp(eta*v[0][0])};
    let mass=t.mass;
    const rows=t.rows.map((r,c)=>{
        const w=r.map((z,i)=>z*Math.exp(eta*v[c][i])),s=sum(w);
        need(s>0&&Number.isFinite(s),"posterior");
        mass*=s;
        // T_ii = 3/4 and T_ij = 1/12 for all j != i.
        const next=w.map(z=>1/12+(2/3)*(z/s));
        need(Math.abs(sum(next)-1)<1e-12,"transition");
        return next;
    });
    return {...t,rows,mass};
}
function game(){
    let state=init(),pending=false,phase=0,totalCharge=0;
    function next(tables){
        need(!pending&&phase<3,"phase");
        need(each(tables,4,legal),"expert table");
        const x=tables.map(t=>t.map(v=>v.slice()));
        const m=seq(8,c=>mix(state,c));
        const rows=seq(32,r=>choose(x.map(t=>t[r]),m[r>>2]));
        const q=rows.map(t=>t.q);
        need(legal(q),"output");
        const charge=Math.max(...rows.map(v=>v.epsilon));
        const info={crossed:sum(rows.map(t=>+t.crossed)),evaluations:sum(rows.map(t=>t.evaluations)),
                    charge,rounding:Math.max(...rows.map(t=>t.rounding))};
        let used=false;
        pending=true;
        function close(panel){
            need(pending&&!used,"reuse");
            need(each(panel,32,r=>each(r,3,Number.isSafeInteger)&&r[0]>=r[1]&&r[1]>=r[2]&&r[2]>=0),"labels");
            const n=sum(panel.map(r=>r[0]));need(n>0&&n<=65536,"size");
            const loss=losses(q,panel),advice=x.map(v=>losses(v,panel));
            const delta=seq(2,h=>seq(2,k=>seq(8,c=>seq(4,i=>loss[h][k][c]-advice[i][h][k][c]))));
            const updated=state.map(t=>posterior(t,delta[t.h][t.k]));
            const before=sum(state.map(r=>r.mass)),after=sum(updated.map(r=>r.mass));
            need(after>0&&Math.log(after/before)<=charge+1e-12,"one step");
            totalCharge+=charge;
            need(Math.log(after)<=totalCharge+1e-12,"cumulative");
            state=updated;phase++;pending=false;used=true;
            return {delta,after,info:{...info},totalCharge};
        }
        return {q:q.map(v=>v.slice()),info,close};
    }
    return {next};
}
module.exports={game,choose,losses,U,seq,sum,need};
