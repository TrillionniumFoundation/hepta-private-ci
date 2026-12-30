"use strict";
// Predict the residual lifetime in user runs. This module receives no future label.
function predictor(){
    const ok=(p,m)=>{if(!p)throw Error(m)};
    const positive=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]];
    const prior=positive.flatMap(row=>row.flatMap(x=>[x,12-x]));
    const empty=()=>Array(32).fill(0);
    function verify(w) {
        ok(Array.isArray(w)&&w.length===32,"shape");
        for (let i=0;i<32;i++)
            ok(Number.isInteger(w[i])&&w[i]>=0&&w[i]<=65536,"range");
        for(let i=0;i<16;i+=2) {
            const a=w[i]+w[i+1], b=w[i+16]+w[i+17];
            ok(a===b&&w[i]>=w[i+16],"nested");
        }
        return w;
    }
    function patch(base, closed) {
        const next=verify(base).slice();
        for(const [c,x,y] of closed) {
            ok(Number.isInteger(c)&&c>=0&&c<8&&[0,1].includes(x)&&[0,1].includes(y)&&x>=y,"event");
            next[c*2+1-x]++; next[16+c*2+1-y]++;
        }
        return verify(next);
    }
    function view(w,c,h) {
        ok(Number.isInteger(c)&&c>=0&&c<8&&(h===0||h===1),"address");
        const i=16*h+2*c;
        return [prior[i]+w[i],12+w[i]+w[i+1]];
    }
    function prob(w,c,h) { const [n,d]=view(w,c,h);return n/d; }
    function normalize(t) {
        ok(typeof t==="string","text");
        return t.toLowerCase().replace(/[\u2018\u2019]/g,"'").replace(/\s+/g," ").trim();
    }
    const user=t=>Number(/\b(thank(s| you)?|thx|bye|goodbye|that('s| is) (it|all)|nothing else|no more|all i need|no further|have a (good|nice|great) (day|one|night))\b/.test(t));
    const close=t=>Number(/\b(bye|goodbye|good bye|take care|have (a |an )?(nice|wonderful|good|great|lovely|pleasant|excellent|enjoyable) (day|one|trip|night|stay|evening|weekend|time|meal)|welcome|my pleasure|happy to help|glad (i|to)|thank(s| you) for|enjoy (your|the)|come back|see you)\b/.test(t));
    const ask=t=>Number(t.includes("?")||/\b(anything else|what (is|would|do|time|day)|would you|do you|can i|could you|shall i|how (many|can|may|about)|which (one|would)|let me know|is there)\b/.test(t));
    // Binary coincidence neuron for each row. Dot product plus a row bias
    // is 1 minus Hamming distance. Every binary event excites exactly one row.
    const weights=Array.from({length:8},(_,c)=>{
        const b=[c>>2,c>>1&1,c&1];return [1-b[0]-b[1]-b[2],...b.map(x=>x*2-1)];
    });
    function fire(u,a,q){
        const spike=weights.map(([b,x,y,z])=>Number(b+x*u+y*a+z*q>0));
        ok(spike.reduce((a,b)=>a+b,0)===1,"spike");
        return spike.indexOf(1);
    }
    function stream(){
        let recent=0, theta=0, history=[];
        return function(role,phrase) {
            const t=normalize(phrase);
            if(role==="U"){
                recent=user(t);
                theta=(3*theta+recent)/4;
                history.push(recent);
                return null;
            }
            ok(role==="S","speaker");
            // A content-independent masked attention head. Relative score -d log 4.
            let den=0,num=0;
            for(let i=history.length-1;i>=0;i--) {
                const w=4**(i+1-history.length);den+=w;num+=w*history[i];
            }
            const attended=Number(num*2>den), a=close(t), q=ask(t);
            const c=fire(recent,a,q), masked=4*attended+2*a+q;
            ok(c===masked,"attention parity");
            return {c,slow:fire(Number(theta>=.5),a,q),forget:fire(0,a,q),masked};
        };
    }
    // Only after the transcript closes, count future contiguous runs spoken by users.
    function project(turns) {
        const step=stream(), pending=[];
        let runs=0,prev="S";
        for(const [role,s] of turns){
            const r=step(role,s);
            if(role==="U"&&prev!=="U")runs++;
            if(r)pending.push({...r,past:runs});
            prev=role;
        }
        return pending.map(e=>({...e,x:Number(runs-e.past>=1),y:Number(runs-e.past>=3)}));
    }
    return {prior,weights,empty,verify,patch,view,prob,stream,fire,project};
}
if(typeof module!=="undefined")module.exports=predictor;
