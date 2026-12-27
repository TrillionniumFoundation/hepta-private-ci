"use strict";

// Exact count moments. The input contains only the published histogram.
function calculate(raw) {
    const hist = JSON.parse(raw).training.meta.observers.map(BigInt);
    const pow = (a,k)=>a**BigInt(k);
    function requireThat(ok) { if (!ok) throw new Error("moment mismatch"); }
    function weight(r,k) {
        const z = 1n-pow(1n-r,k);
        requireThat(z%r===0n);
        return z/r;
    }
    function binom(n,k) {
        let out=1n;
        for (let i=0;i<k;i++) out=out*BigInt(n-i)/BigInt(i+1);
        return out;
    }
    function unbias(n,k) {
        const values = [0n];
        for (let m=1;m<=k;m++) {
            let z=pow(n,m-1);
            for (let j=0;j<m;j++) z-=binom(m,j)*pow(n-1n,m-j)*values[j];
            requireThat(z===weight(n,m));
            values.push(z);
        }
        return values.map(String);
    }
    // A and B have k and h observers, sharing c of them.
    function covariance(n,k,h,c,r,s) {
        const u = k+h-c, ar=n-r, as=n-s;
        const den = pow(n,u);
        let sa=0n,sb=0n,prod=0n;
        for (let j=0n;j<den;j++) {
            const a = Array(Number(n)).fill(0);
            const b = a.slice();
            let w=j;
            for (let i=0;i<u;i++) {
                const cell=Number(w%n);
                w/=n;
                if (i<k) a[cell]++;
                if (i<c || i>=k) b[cell]++;
            }
            const sum = (counts,t)=>counts.reduce((z,v)=>z+weight(t,v),0n);
            const x=sum(a,r),y=sum(b,s);
            sa+=x;
            sb+=y;
            prod+=x*y;
        }
        // Clear both assignment denominators, including the product of means.
        const distinct = pow(ar,k-c)*pow(as,h-c);
        const same=pow(n-r-s+r*s,c),different=pow(n-r-s,c);
        const rhs=n*distinct*(den*(same+(n-1n)*different)-n*pow(ar*as,c)*pow(n,u-c));
        requireThat((prod*den-sa*sb)*r*s===rhs);
        if (r===n && s===n && (c<k || c<h)) requireThat(prod*den===sa*sb);
        if (c<=1) requireThat(prod*den===sa*sb);
    }
    let checked=0;
    for (const n of [2n,4n]) for(let k=1;k<=3;k++) for(let h=1;h<=3;h++)
        for(let c=0;c<=Math.min(k,h);c++) for(const r of new Set([1n,n/2n,n]))
            for(const s of new Set([1n,n/2n,n])) {covariance(n,k,h,c,r,s);checked++;}
    const rows = {};
    for (const n of [8n,32n]) {
        const v=hist.map((_,i)=>(pow(n-1n,i+1)+(n-1n)*pow(-1n,i+1))/n);
        const total=p=>v.reduce((t,x,i)=>t+x*pow(hist[i],p),0n);

        requireThat(hist.reduce((a,b)=>a+b)===2553n);
        requireThat(total(1)<=total(2));
        const width = hist.length;
        requireThat(width===6 && hist[5]===1n);
        const denominator=pow(n,width-1);
        // Maximum absolute contribution of a key to any subtree and sharding.
        const limit = 1n<<23n;
        const bounds = {};
        for (const mode of ["full","dense","cap","second","third","half"]) {
            function value(j) {
                if (mode==="cap") return weight(n,Math.min(j,2));
                if (mode==="second" || mode==="third")
                    return BigInt(j)-n*binom(j,2)+(mode==="third"?n*n*binom(j,3):0n);
                return weight(mode==="full"?n:mode==="half"?n/2n:1n,j);
            }
            const dp=[0n];
            const max=(x,y)=>x>y?x:y;
            const abs=x=>x<0n?-x:x;
            for (let i=1;i<=width;i++) {
                let next=dp[i-1];
                for (let j=1;j<=i;j++) next=max(next,abs(value(j))+dp[i-j]);
                dp.push(next);
            }
            const others=hist.slice(0,-1).reduce((z,k,j)=>z+k*dp[j+1],0n);
            const all=others+dp[width];
            bounds[mode]=String(all);
            if (mode==="full" && n===32n) {
                let split=dp[width-1];
                for (let j=1;j<width;j++) split=max(split,abs(value(j))+dp[width-j]);
                requireThat(others+split<limit);
                requireThat(value(width)+others < -limit);
                requireThat(all<(1n<<31n));
                bounds.split=String(others+split);
                bounds.collisionCeiling=String(value(width)+others);
            } else requireThat(all<limit);
        }
        let depths=0, deepest=0;
        for(let j=1;j<Number(n);j++) {
            let k=j,d=0;
            while(k) { k=Math.floor((k-1)/2);d++; }
            depths+=d; deepest=Math.max(deepest,d);
        }
        bounds.maximumExtraBytes=n===32n ? 9*deepest : 0;
        bounds.meanExtraBytes=n===32n ? String(9*depths)+"/"+String(pow(n,width)) : "0";

        rows[String(n)] = {
            bounds,coefficients:unbias(n,width),variances:v.map(String),
            lower:String(total(1)),upper:String(total(2)),
            rareVariance:String(v[width-1]),allTogetherChance:"1/"+String(denominator),
            anyOfSixteenUnionUpper:"16/"+String(denominator)
        };
    }
    return {checked,histogram:hist.map(String),rows};
}
if (typeof module!=="undefined" && require.main===module) {
    const file = require("path").join(__dirname,"../direct_cancel_occurrence24/fit.json");
    console.log(JSON.stringify(calculate(require("fs").readFileSync(file,"utf8"))));
}
