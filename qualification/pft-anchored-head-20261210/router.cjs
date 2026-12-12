/* Exact two-owner score gate. Hidden and weight arrays contain binary32 WORDS.
 * fit receives two column-major blocks of local features; at inference each
 * owner evaluates its own score. No target or prefix labels enter decide().
 * Not a transport or deployment service. BigInts are not serialized implicitly.
 */
"use strict";
function router(A,D) {
    const Q=1n<<149n;
    const check=(ok,s)=>{if(!ok)throw new RangeError(s);};
    const abs=a=>a<0n?-a:a;
    const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const c=a%b;a=b;b=c;}return a;};
    function gram(owner,H) {
        check((owner===0||owner===1)&&H.length===49,"panel width");
        const X=H.map(h=>{
            check(h.length===256,"owner width");
            return Array.from(h,A.integerOfF32);
        });
        const raw=X.map((x,i)=>X.slice(0,i+1).map(y=>x.reduce((s,v,k)=>s+v*y[k],0n)));
        return {owner,raw};
    }
    function coefficients(parts) {
        check(parts.length===2&&parts[0].owner===0&&parts[1].owner===1,"owners");
        const full=Array.from({length:49},(_,i)=>Array.from({length:49},(_,j)=>{
            const x=Math.max(i,j), y=Math.min(i,j);
            return parts[0].raw[x][y]+parts[1].raw[x][y];
        }));
        // G is X^T X, with hidden units 2^-149. Solve G beta = 2^149 y.
        // Divide out a common exact factor for efficiency (not an approximation).
        const rhs=full.map((_,j)=>j<13?Q:0n);
        const div=full.reduce((a,row)=>row.reduce(gcd,a),Q);
        const solve=D.solve(full.map(row=>row.map(x=>x/div)),[rhs.map(x=>x/div)]);
        const {rows,num,den}=solve.model;
        const v=Array(49).fill(0n);rows.forEach((k,i)=>{v[k]=num[0][i];});
        return {v,den,rank:solve.rank};
    }
    // Round the exact rational n/d once, not a float64 approximation to it.
    function quantize(n,d) {
        check(d>0n,"denominator");
        const z=abs(n)*Q;
        const sign=n<0n?0x80000000:0;
        let lo=0,hi=0x7f7fffff;
        while(lo<hi) {
            const j=Math.ceil((lo+hi)/2);
            if(A.integerOfF32(j)*d<=z)lo=j;else hi=j-1;
        }
        const l=z-A.integerOfF32(lo)*d;
        const next=lo===0x7f7fffff?(1n<<277n):A.integerOfF32(lo+1);
        const r=next*d-z;
        if(l>r||(l===r&&lo%2===1))lo++;
        check(lo<=0x7f7fffff,"gate overflow");
        return sign+lo;
    }
    function local(owner,H,coef) {
        check((owner===0||owner===1)&&H.length===49&&H.every(h=>h.length===256),"owner block");
        return {owner,words:Array.from({length:256},(_,k)=>quantize(
            H.reduce((s,h,j)=>s+A.integerOfF32(h[k])*coef.v[j],0n),coef.den))};
    }
    function partial(model,h) {
        check(model.words.length===256&&h.length===256,"width");
        const n=model.words.reduce((s,w,j)=>s+A.integerOfF32(w)*A.integerOfF32(h[j]),0n);
        return {owner:model.owner,n};
    }
    function decide(left,right) {
        const limit=256n*A.F32_MAX_INT*A.F32_MAX_INT;
        check(left.owner===0&&right.owner===1&&abs(left.n)<=limit&&abs(right.n)<=limit,"bad scores");
        const raw=left.n+right.n;
        return {raw,route:raw>=(1n<<297n)?"edited":"original"};
    }
    function verify(parts,blocks) {
        check(parts.length===2&&blocks.length===2&&blocks.every(H=>H.length===49),"panel");
        let editMin=null,protectMax=null;
        for(let j=0;j<49;j++) {
            const {raw}=decide(partial(parts[0],blocks[0][j]),partial(parts[1],blocks[1][j]));
            if(j<13) {
                if(editMin===null||editMin>raw)editMin=raw;
            } else if(protectMax===null||protectMax<raw)protectMax=raw;
        }
        const ok=editMin>=3n*(1n<<296n)&&protectMax<=(1n<<296n);
        return {ok,editMin,protectMax};
    }
    function fit(blocks) {
        check(blocks.length===2,"owner count");
        const coeff=coefficients(blocks.map((H,i)=>gram(i,H)));
        const models=blocks.map((H,i)=>local(i,H,coeff));
        const review=verify(models,blocks);
        check(review.ok,"stored float32 gate failed exact separation");
        return {models,review,rank:coeff.rank};
    }
    // Alternative explicit deployment representation. This is not a float32 vector.
    // If a finite-precision direction is insufficient, retain rational words.
    function rationalLocal(owner,H,coeff) {
        check((owner===0||owner===1)&&H.length===49&&H.every(h=>h.length===256),"owner block");
        const raw=Array.from({length:256},(_,k)=>H.reduce(
            (v,h,j)=>v+A.integerOfF32(h[k])*coeff.v[j],0n));
        const div=raw.reduce(gcd,coeff.den);
        return {owner,num:raw.map(x=>x/div),den:coeff.den/div};
    }
    function rationalPartial(model,h) {
        check(model.num.length===256&&h.length===256&&model.den>0n,"rational width");
        const n=model.num.reduce((s,w,k)=>s+w*A.integerOfF32(h[k]),0n);
        return {owner:model.owner,n,d:model.den*Q};
    }
    function rationalDecide(l,r) {
        check(l.owner===0&&r.owner===1&&l.d>0n&&r.d>0n,"rational owners");
        const n=l.n*r.d+r.n*l.d, d=l.d*r.d;
        return {n,d,route:2n*n>=d?"edited":"original"};
    }
    function rationalFit(blocks) {
        check(blocks.length===2,"two owners");
        const c=coefficients(blocks.map((H,i)=>gram(i,H)));
        const models=blocks.map((H,i)=>rationalLocal(i,H,c));
        for(let j=0;j<49;j++) {
            const v=rationalDecide(...models.map((m,i)=>rationalPartial(m,blocks[i][j])));
            check(v.n===(j<13?v.d:0n),"exact rational panel");
        }
        return {models,rank:c.rank};
    }
    return {rationalLocal,rationalPartial,rationalDecide,rationalFit,gram,coefficients,local,partial,decide,verify,fit,quantize};
}
if(typeof module!=="undefined"&&module.exports)module.exports=router(require("./exact_head.cjs"),require("./direct.cjs"));
