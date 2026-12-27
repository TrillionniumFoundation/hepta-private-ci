// Exact conditional risk in a known finite catalog. No random inputs or libraries.
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
const prior = readFileSync(new URL("./catalog_prior.json", import.meta.url));
const hash = data => createHash("sha256").update(data).digest("hex");
function check(ok) { if (!ok) throw new Error("catalog risk certificate"); }
check(hash(prior) === "cd6ee872c50b4ccb61a2cd6c8bd751ee8452a8a9afa4b046326a566419fabeb6");
const catalog = JSON.parse(prior);
const W=1n<<192n, S=1n<<32n, L=3865470566, eps=10n**12n;
const B=5404319552844595n, D=1n<<53n, C=4n*D;
const h=10n, scale=D**h, A=(scale-B**h)*D/(D-B);
const qfloor=(x,d)=>x>=0n?x/d:-((-x+d-1n)/d), ceil=(x,d)=>-qfloor(-x,d);
const units=10n**24n;
const interval=([lo,hi],d)=>[qfloor(lo*units,d*W),ceil(hi*units,d*W)];
const pair=([lo,hi])=>[Number(lo),Number(hi)];
const sum=(x,y)=>[x[0]+y[0],x[1]+y[1]];
const mult=(x,n)=>[n*x[0],n*x[1]];
const sub=(x,y)=>[x[0]-y[1],x[1]-y[0]];
function weighted(data, [a,b,c]) {
    return sum(sum(mult(data[0],a),mult(data[1],b)),mult(data[2],c));
}
function counts(n) {
    const f=[1n], out=[];
    for(let i=1;i<=n;i++)f.push(BigInt(i)*f[i-1]);
    for(let i=0;i<=n;i++)for(let j=0;j<=n-i;j++) {
        const k=n-i-j;
        out.push([BigInt(i),BigInt(j),BigInt(k),f[n]/(f[i]*f[j]*f[k])]);
    }
    check(out.reduce((a,x)=>a+x[3],0n)===3n**BigInt(n));
    return out;
}
const train=counts(12), future=counts(32), N=3n**12n, M=3n**32n, T=M*M;
check(train.length===91 && future.length===561);
const noChange={anyLoss:0n,bothAbove:0n,gain:[0n,0n],above:false};
function dyadic(n,d) {
    const sign=n<0n?-1n:1n, a=sign*n;
    const u=1n<<BigInt(a.toString(2).length-53), m=a/u, r=a%u;
    const rounded=2n*r>u || (2n*r===u && m%2n) ? m+1n : m;
    check(rounded*u*W%d===0n);
    return sign*rounded*u*W/d;
}
function solve({r,q_denominator:den,gamma,optimum,proof,expected_test_gain:ref}) {
    const g=gamma===-0.125?-(D/2n):-B;
    check(gamma===-0.125 || gamma===-0.15);
    const atoms=[-1n,0n,1n].map(j=>{
        const m=8n*BigInt(r)+j, d=scale*BigInt(den)*1024n;
        const coeff=(factor,s)=>dyadic(factor*(s-m),d);
        return [coeff(-(B**h),-1024n),coeff(-(B**h),1024n),coeff(A,-2048n),coeff(A,2048n)];
    });
    const cache=new Map();
    function value(x) {
        check(Number.isInteger(x) && Math.abs(x)<=L);
        if(!cache.has(x))cache.set(x,atoms.map(([u,v,p,q])=>{
            const t=BigInt(x);
            const tx=(q-p)*t, rx=(v-u)*t;
            check(tx%(4n*S)===0n && rx%(2n*S)===0n && (p+q)%2n===0n && (u+v)%2n===0n);
            const c=(u+v)/2n+rx/(2n*S);
            let a=(p+q)/2n+tx/(4n*S), b=a;
            const poly=z=>4n*B*W*z+g*z*z;
            for(let i=0;i<10;i++){
                check(-W<=a && a<=b && b<=W);
                a=c+qfloor(poly(a),W*C);
                b=c+ceil(poly(b),W*C);
            }
            check(-W<=a && a<=b && b<=W);
            return [a,b];
        }));
        return cache.get(x);
    }
    const pop=[1n,1n,1n];
    const score=(x,w)=>weighted(value(x),w);
    // Ternary search, then compare all points left in the small interval.
    function best(w) {
        let a=-L,b=L;
        while(b-a>10) {
            const d=Math.floor((b-a)/3), left=a+d, right=b-d;
            const p=score(left,w), q=score(right,w);
            if(p[1]<q[0])a=left+1;
            else { check(q[1]<p[0]); b=right-1; }
        }
        let x=a;
        for(let i=a+1;i<=b;i++) {
            const p=score(i,w), q=score(x,w);
            if(q[1]<p[0])x=i;
            else check(p[1]<q[0]);
        }
        check(Math.abs(x)<L && [-1,1].every(j=>score(x+j,w)[1]<score(x,w)[0]));
        return x;
    }
    const target=best(pop);
    check(target===optimum);
    const modes=["population","expected_floor","full_or_hold","optimal_risk"];
    const out=Object.fromEntries(modes.map(k=>[k,{
        changed:0n, above:0n, anyLoss:0n, bothAbove:0n, gain:[0n,0n],
        maxConditionalLoss:0n
    }]));
    const records=[], moves=[];
    let probes=0, partial=0n;
    for(const w of train) {
        const [a,b,c,m]=w, old=best(w), dir=Math.sign(target-old), end=Math.abs(target-old);
        const memo=new Map([[0,noChange]]);
        function classify([lo,hi],n) {
            if(lo*eps>n*W)return true;
            check(hi*eps<n*W);
            return false;
        }
        function evaluate(distance) {
            if(memo.has(distance))return memo.get(distance);
            check(0<distance && distance<=end && Number.isInteger(distance));
            const x=old+distance*dir;
            const delta=value(x).map((v,i)=>sub(v,value(old)[i]));
            const gain=weighted(delta,pop);
            check(gain[0]>0n);
            let loss=0n, win=0n;
            for(const f of future) {
                const [lo,hi]=weighted(delta,f);
                if(hi<0n)loss+=f[3];
                else {
                    check(lo>0n);
                    if(classify([lo,hi],32n))win+=f[3];
                }
            }
            const info={anyLoss:T-(M-loss)**2n,bothAbove:win*win,gain,above:classify(gain,3n)};
            memo.set(distance,info);
            probes++;
            return info;
        }
        const ok=x=>x.anyLoss*100n<=T;
        const full=evaluate(end);
        const paid=end===0?[0n,0n]:sub(score(old,w),score(target,w));
        const row=[a,b,c,m,BigInt(old),BigInt(+full.above),...interval(full.gain,3n),...interval(paid,12n)];
        check(row.every(x=>BigInt(Number(x))===x));
        records.push(row.map(Number));
        let left=0,right=end;
        while(left<right) {
            const mid=Math.floor((left+right+1)/2);
            if(ok(evaluate(mid)))left=mid;
            else right=mid-1;
        }
        const choice=evaluate(left);
        check(ok(choice) && (left===end || !ok(evaluate(left+1))));
        if(left>0 && left<end)partial+=m;
        moves.push([Number(a),Number(b),Number(c),old,target,old+dir*left]);
        const values=[full,full.above?full:noChange,ok(full)?full:noChange,choice];
        for(const [i,k] of modes.entries()) {
            const z=out[k], result=values[i];
            if(result!==noChange)z.changed+=m;
            if(result.above)z.above+=m;
            if(result.anyLoss>z.maxConditionalLoss)z.maxConditionalLoss=result.anyLoss;
            z.anyLoss+=m*result.anyLoss;
            z.bothAbove+=m*result.bothAbove;
            z.gain=sum(z.gain,mult(result.gain,m));
        }
    }
    check(hash(JSON.stringify(records))===proof);
    for(const k of modes)out[k].gain=interval(out[k].gain,3n*N);
    check(pair(out.population.gain).every((x,i)=>x===ref[i]));
    check(out.optimal_risk.changed===out.full_or_hold.changed+partial);
    return {r,den,gamma,partial,moves:hash(JSON.stringify(moves)),probes,out};
}
const families=catalog.families.map(solve);
check(families.length===24);
console.log(JSON.stringify({denominators:{changed:N,above:N,partial:N,anyLoss:N*T,
    bothAbove:N*T,maxConditionalLoss:T,gain:"units of 10^-24"},families},
    (_,v)=>typeof v==="bigint"?v.toString():v));
