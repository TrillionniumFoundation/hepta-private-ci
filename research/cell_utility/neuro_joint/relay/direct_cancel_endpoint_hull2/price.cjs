"use strict";

// Independent BigInt checks against the integer floors in audit.json.
// A unit on the price axis is 10^-21 total Brier loss per byte.
function prove(raw) {
    const rows = JSON.parse(raw.replace(/(-?\d{16,})(?=[,\]])/g, '"$1"')).rows;
    const unit = 10n**15n, den = 10n**15n, price = 10n**6n;
    const ids = [0,1,2,3];
    const tables = Object.values(rows);
    for (const r of tables) r.G = r.floor.map(z => z.map(BigInt));
    const A = rows["fixed/all/all"], B = rows["reverse/all/side1"];
    function demand(v) { if (!v) throw Error("incomplete certificate"); }
    function dot(u,v) { return u.reduce((z,x,j)=>z+x*v[j],0n); }
    function mv(G,x) { return G.map(row=>dot(row,x)); }
    function min(v) {return v.reduce((a,b)=>a<b?a:b);}
    function max(v) {return v.reduce((a,b)=>a>b?a:b);}
    function floor(a,b) {return a<0n?-((-a+b-1n)/b):a/b;}
    function ceil(a,b) {return -floor(-a,b);}
    // At a pure endpoint i, 2(G_ii-G_ij) bounds the gain toward vertex j.
    function upper(r,i,j) {
        return i===j ? 0n : 2n*(r.G[i][i]+1n-r.G[i][j]);
    }
    demand(tables.length===8 && A.increment===8372 && B.increment===1288);
    // Without any updates, B has dense local as its optimal local-only mixture.
    demand(upper(B,1,0)<0n);
    // With only ring installed, even an arbitrary local/synced blend fails versus dense.
    const ring = B.G[1][1]+1n-B.G[3][3]+max([upper(B,3,0),upper(B,3,2)]);
    demand(ring<0n && 368+B.increment>644);
    // With only dense installed, A cannot beat ring local.
    const dense = A.G[0][0]+1n-A.G[3][3]+max([upper(A,3,1),0n]);
    demand(dense<0n);
    // All remaining candidates pay for both priors and ongoing updates.
    const w = 50649175054892n, x = [0n,0n,w,den-w];
    const lambda = 443897736555174n;
    const ratios = [];
    function margin(row,b) {
        const extra = BigInt(row.increment+row.panels*(b===0?460:184));
        const gx = mv(row.G,x);
        const L = dot(gx,x);
        const base = row.G[b][b];
        // Floors on G give L ≤ true quadratic (scaled) ≤ L+den².
        const lo = floor(price*((base-1n)*den*den-L),extra*den*den);
        const hi = ids.map(i=>ceil(price*((base+2n)*den*den+L-2n*den*gx[i]),extra*den*den));
        return {lo,hi};
    }
    for (const r of tables) for (const b of [0,1]) ratios.push(margin(r,b).lo);
    const lower = min(ratios);
    const a = margin(A,0), b = margin(B,1);
    const upperBound = max(ids.map(i=>ceil(lambda*a.hi[i]+(den-lambda)*b.hi[i],den)));
    demand(lower>0n && lower<=upperBound);
    // With only the aggregate constraints and four pure comparators, ties are exact.
    for (const tag of ["fixed","reverse"]) for (const key of ["all","unseen"]) {
        const row = rows[tag+"/all/"+key];
        const costs = [368,644,368,644].map((v,i)=>BigInt(v*row.panels+(i>1?row.increment:0)));
        for (const c of [0n,unit/100000n]) {
            demand(ids.every(j=>j===2 || row.G[2][2]+1n+c*costs[2]<row.G[j][j]+c*costs[j]));
        }
    }
    const worst = max([0,1,3].map(j=>upper(A,2,j)));
    demand(worst<0n && worst+BigInt(A.increment)*(unit/100000n)<0n);
    return {priceScale:"1e-21",lower:String(lower),upper:String(upperBound),
            weightScale:"1e-15",weightRingSync:String(w),dualFixedFull:String(lambda),
            ringOnlyCeiling:String(ring),denseOnlyCeiling:String(dense),
            fixedFullAlternativeSlope:String(worst),aggregateFourExact:"0"};
}
if (typeof module!=="undefined" && require.main===module) {
    const raw = require("fs").readFileSync(require("path").join(__dirname,"audit.json"),"utf8");
    console.log(JSON.stringify(prove(raw)));
}
