/* Exact student-side direct synthesis. No dependencies. Node CommonJS or hosted V8.
 * X[k][j] = integer hidden feature k at prefix j. T[i][j] is the desired
 * change in integer output units. Scale the resulting map by output / input unit.
 * No target, panel membership, or input ID is used by evaluate().
 */
"use strict";
const Direct = (()=>{
    const fail = (msg) => { throw new RangeError(msg); };
    const abs = x => x < 0n ? -x : x;
    function gcd(a,b) {
        a=abs(a); b=abs(b);
        while(b) { const t=a%b; a=b; b=t; }
        return a;
    }
    function rect(A,n) {
        if(!Array.isArray(A)||!A.length||!Number.isInteger(n)||n<1) fail("empty matrix");
        for(const row of A) {
            if(!Array.isArray(row)||row.length!==n) fail("ragged matrix");
            for(const x of row) if(typeof x!=="bigint") fail("integer data required");
        }
    }
    function primitive(a) {
        let d=0n;
        for (const x of a) { d=gcd(x,d); if(d===1n) break; }
        return d>1n?a.map(x=>x/d):a;
    }
    // Select an invertible minor over Q. The pivots need not be sorted.
    function select(X,m) {
        const rows=[], cols=[], basis=[];
        for(let k=0;k<X.length && rows.length<m;k++) {
            let v=primitive(X[k].slice());
            for(let u=0;u<basis.length;u++) {
                const p=cols[u], z=v[p], b=basis[u];
                if(z!==0n) v=primitive(v.map((x,j)=>b[p]*x-z*b[j]));
            }
            const j=v.findIndex(x=>x!==0n);
            if(j>=0) { rows.push(k); cols.push(j); basis.push(v); }
        }
        return {rows,cols};
    }
    function exact(x,y) {
        if(y===0n||x%y!==0n) fail("non-exact division");
        return x/y;
    }
    function evaluate(model,h) {
        if(!Array.isArray(h)||h.length!==model.d||model.den<=0n) fail("invalid evaluation");
        const vals=model.num.map(row=>{
            let sum=0n;
            for(let k=0;k<model.rows.length;k++)
                sum+=row[k]*h[model.rows[k]];
            return sum;
        });
        return {num:vals,den:model.den};
    }
    function verify(X,T,model) {
        const m=X[0].length;
        rect(X,m); rect(T,m);
        if(model.d!==X.length||model.num.length!==T.length||
            typeof model.den!=="bigint"||model.den<=0n||
            new Set(model.rows).size!==model.rows.length||
            model.rows.some(k=>!Number.isInteger(k)||k<0||k>=X.length)) fail("invalid witness");
        let terms=0;
        for(let i=0;i<T.length;i++) {
            const row=model.num[i];
            if(row.length!==model.rows.length) fail("invalid row dimensions");
            for(let j=0;j<m;j++) {
                let z=0n;
                for(let k=0;k<row.length;k++) {z+=row[k]*X[model.rows[k]][j]; terms++;}
                if(z!==model.den*T[i][j]) fail("incompatible panel or invalid witness");
            }
        }
        return terms;
    }
    // Solve S^T N^T = det(S)*T_restricted^T via fraction-free elimination.
    // For deficient rank this returns a sparse solution when compatible.
    function solve(X,T) {
        const m=X[0].length;
        rect(X,m); rect(T,m);
        const {rows,cols}=select(X,m), r=rows.length, out=T.length;
        const aug=cols.map(j=>[...rows.map(k=>X[k][j]),...T.map(row=>row[j])]);
        let prev=1n, cells=0, swaps=0;
        for(let k=0;k<r-1;k++) {
            let p=k;
            while(p<r&&aug[p][k]===0n) p++;
            if(p===r) fail("pivot rank error");
            if(p!==k) { [aug[p],aug[k]]=[aug[k],aug[p]]; swaps++; }
            const pivot=aug[k][k];
            for(let i=k+1;i<r;i++) {
                for(let j=k+1;j<r+out;j++) {
                    aug[i][j]=exact(aug[i][j]*pivot-aug[i][k]*aug[k][j],prev);
                    cells++;
                }
                aug[i][k]=0n;
            }
            prev=pivot;
        }
        let den=r?abs(aug[r-1][r-1]):1n;
        if(den===0n) fail("singular selected minor");
        let num=T.map((_,a)=>{
            const v=Array(r).fill(0n);
            for(let k=r-1;k>=0;k--) {
                let z=den*aug[k][r+a];
                for(let j=k+1;j<r;j++) z-=aug[k][j]*v[j];
                v[k]=exact(z,aug[k][k]);
            }
            return v;
        });
        const g=num.reduce((d,row)=>row.reduce(gcd,d),den);
        den/=g; num=num.map(row=>row.map(x=>x/g));
        const model={d:X.length,rows,num,den};
        const verifiedTerms=verify(X,T,model);
        return {model,rank:r,cols,cells,swaps,verifiedTerms};
    }
    function mean(parts) {
        if(!parts.length) fail("empty set");
        let den=1n;
        for(const p of parts) {
            if(p.den<=0n||p.num.length!==parts[0].num.length) fail("profile mismatch");
            den=den/gcd(den,p.den)*p.den;
        }
        return {num:parts[0].num.map((_,i)=>parts.reduce((s,p)=>s+p.num[i]*(den/p.den),0n)),
                den:den*BigInt(parts.length)};
    }
    return {solve,verify,evaluate,mean};
})();
if(typeof module!=="undefined"&&module.exports) module.exports=Direct;
