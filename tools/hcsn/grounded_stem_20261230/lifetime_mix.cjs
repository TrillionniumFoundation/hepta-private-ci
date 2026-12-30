"use strict";
function mixture(P, transfer) {
    const guard=(v,m)=>{if(!v)throw Error(m)};
    const names=["global","prior","transfer","fresh","light","carry","question","position"];
    const count=n=>Array.from({length:n},()=>[0,0,0]);
    const blank=()=>({version:1,dialogs:0,events:0,context:count(8),total:count(1),
        question:count(4),position:count(32),cost:Array(names.length).fill(0)});
    const normalize=a=>{let m=Math.min(...a);const v=a.map(x=>Math.exp(m-x)),s=v.reduce((x,y)=>x+y,0);
        return v.map(x=>x/s)};
    function check(s){
        guard(s.version===1&&Number.isSafeInteger(s.events)&&Number.isSafeInteger(s.dialogs)&&
          s.events>=s.dialogs&&s.dialogs>=0&&s.events<=65536,"state range");
        for(const [k,n] of [["total",1],["context",8],["question",4],["position",32]]) {
            guard(s[k].length===n,"shape");
            let agg=[0,0,0];
            for(const r of s[k]){
                guard(r.length===3&&r.every(Number.isSafeInteger)&&r[0]>=r[1]&&r[1]>=r[2]&&r[2]>=0,"label");
                for(let i=0;i<3;i++)agg[i]+=r[i];
            }
            guard(agg[0]===s.events&&agg.every((v,i)=>v===s.total[0][i]),"counts");
        }
        guard(s.cost.length===names.length&&s.cost.every(x=>Number.isFinite(x)&&x>=0),"NLL");
        return s;
    }
    const zero=P.empty(), donor=Object.freeze(P.verify(transfer.slice()));
    const position=(c,t)=>4*c+(t<2?0:t<5?1:t<8?2:3);
    function address(c,t) {
        guard(Number.isSafeInteger(c)&&c>=0&&c<8&&Number.isSafeInteger(t)&&t>=0,"address");
        return {total:0,context:c,question:c%4,position:position(c,t)};
    }
    function forecast(s,c,t) {
        const ids=address(c,t), weights=normalize(s.cost);
        const single=h=>{
            const local=(k,p,n)=>{
                const r=s[k][ids[k]];
                return (n*p+r[h+1])/(n+r[0]);
            };
            const a=P.prob(zero,c,h),b=P.prob(donor,c,h);
            const pred=[
                local("total",P.prob(zero,0,h),12),
                a,b,local("context",a,12),local("context",b,16),
                local("context",b,128),local("question",P.prob(zero,c%4,h),12),
                local("position",local("context",b,16),24)
            ];
            const p=weights.reduce((z,v,i)=>z+v*pred[i],0);
            return [...pred,p];
        };
        const v=[single(0),single(1)];
        guard(v[0].every((z,i)=>z>0&&z<1&&z+1e-14>=v[1][i]&&v[1][i]>0),"ordering");
        return v;
    }
    function close(s,rows) {
        check(s);
        const n=rows.length;
        if(n===0)return {state:s,loss:null};
        const next=JSON.parse(JSON.stringify(s));
        const loss=Array(names.length+1).fill(0);
        // Only at close. Preserve the arrival-time context attached to each event.
        const ordered=rows.slice().sort((a,b)=>a.c-b.c||a.past-b.past||a.x-b.x||a.y-b.y);
        for(const {c,past,x,y} of ordered) {
            guard([0,1].includes(x)&&[0,1].includes(y)&&x>=y,"label");
            const pred=forecast(s,c,past);
            for(let h=0;h<2;h++)pred[h].forEach((p,i)=>{
                loss[i]-=Math.log((h?y:x)?p:1-p)/(2*n);
            });
            for(const [k,j] of Object.entries(address(c,past))) {
                const cell=next[k][j];cell[0]++;cell[1]+=x;cell[2]+=y;
            }
        }
        next.events+=n;next.dialogs++;
        next.cost=next.cost.map((z,i)=>z+loss[i]);
        return {state:check(next),loss};
    }
    const capital=cost=>{const m=Math.min(...cost);
        return m-Math.log(cost.reduce((v,c)=>v+Math.exp(m-c),0)/names.length);};
    return {names:[...names,"mix"],blank,check,forecast,close,capital,normalize};
}
if(typeof module!=="undefined")module.exports=mixture;
