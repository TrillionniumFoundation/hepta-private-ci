// Worst-case pricing under an interval of symmetric disclosure reliability.
// Outward rounding uses BigInt. No fitting, network, or random samples.
function reliabilityStudy() {
    const S = 10n ** 36n;
    const down = (a,b) => a >= 0n ? a/b : -((-a+b-1n)/b);
    const up = (a,b) => -down(-a,b);
    const rat = (a,b=1n) => [down(a*S,b), up(a*S,b)];
    const plus = ([x,y],[a,b]) => [x+a,y+b];
    const diff = ([x,y],[a,b]) => [x-b,y-a];
    const times = ([x,y],[a,b]) => {
        const v = [x*a,x*b,y*a,y*b].sort((p,q) => p<q ? -1 : p>q ? 1 : 0);
        return [down(v[0],S), up(v[3],S)];
    };
    const mix = (a,b,p=rat(1n,2n)) =>
        plus(times(p,a),times(diff(rat(1n),p),b));
    const T = x => times(x,diff(rat(1n),x));
    const minimum = ([x,y],[a,b]) => [x<a ? x : a, y<b ? y : b];
    const maximum = ([x,y],[a,b]) => [x>a ? x : a, y>b ? y : b];
    function enclose([a,b]) {
        const lo = down(a,10n**20n);
        const hi = up(b,10n**20n);
        return [lo.toString(),hi.toString()];
    }
    function U(m) {
        if (m<0n || m>160n) throw new Error("series");
        // Direct alternating partial sums 36 and 37, each rounded outwards.
        let a=1n, b=1n, sum=rat(1n);
        for(let j=1n;j<=37n;j++) {
            a *= -m;
            b *= 160n*j;
            const next=plus(sum,rat(a,b));
            if (j===37n) {
                const e=[next[0],sum[1]];
                return times(diff(rat(1n),e),rat(1n,4n));
            }
            sum=next;
        }
    }
    const paid = m => mix(U(m),U(19n),rat(7n,8n));
    const base = U(24n), d = paid(14n);
    const A = diff(paid(86n),d), B = diff(paid(126n),d);
    const total = plus(A,B);
    const threshold = [down(B[0]*S,total[1]),up(B[1]*S,total[0])];
    const sign = x => x[0]>0n ? 1 : x[1]<0n ? -1 : 0;
    const at = p => sign(diff(times(total,p),B));
    // All excluded output choices and the single-payment fallback are dominated.
    if (A[0]<=0n || B[0]<=A[1] || plus(d,times(A,rat(1n,2n)))[0]<=U(19n)[1]) {
        throw new Error("dominance");
    }
    const highMin = plus(d,times(B,rat(17n,36n)));
    const benefit = plus(times(rat(3n,4n),diff(highMin,base)),diff(d,base));
    if (benefit[0]<=0n || paid(126n)[1]>=S/8n) throw new Error("pay share");

    function value(p,t) {
        const voice = times(A,p);
        const text = times(B,diff(rat(1n),p));
        const a = plus(d,mix(voice,text,t));
        const b = plus(d,times(B,p));
        const low = mix(base,mix(a,b,rat(17n,18n)));
        const high = mix(base,mix(b,a,rat(17n,18n)));
        return T(mix(T(low),T(high)));
    }
    function scenario(x,y) {
        const lo=rat(x,100n), hi=rat(y,100n);
        if (x<50n || x>y || y>100n || !at(lo) || !at(hi)) throw new Error("bounds");
        const worst = t => minimum(value(lo,t),value(hi,t));
        const delta = t => sign(diff(value(lo,t),value(hi,t)));
        function optimum(bits) {
            const N=1n<<bits;
            let left=0n, right=N;
            let method;
            if (at(hi)<0 || (at(lo)<0 && delta(rat(0n))<0)) {
                right=0n;
                method="static";
            } else if (at(lo)>0 || (at(hi)>0 && delta(rat(1n))>0)) {
                left=N;
                method="responsive";
            } else {
                method="intersection";
                if (at(lo)>=0 || at(hi)<=0) throw new Error("crossing");
                while (right-left>1n) {
                    const mid=(left+right)/2n, s=delta(rat(mid,N));
                    if (!s) throw new Error("ambiguous root");
                    if (s>0) left=mid;
                    else right=mid;
                }
                if (delta(rat(left,N))<=0 || delta(rat(right,N))>=0) {
                    throw new Error("not a bracket");
                }
            }
            const a=rat(left,N), b=rat(right,N);
            const va=worst(a), vb=worst(b);
            const pick=sign(diff(va,vb));
            if (left!==right && pick===0) throw new Error("ticket tie");
            const win=pick>0 ? left : right;
            const floor=maximum(va,vb);
            const upper = left===right ? floor :
                minimum(value(lo,a),value(hi,b));
            return {
                tickets:win, method,
                width:[a[0],b[1]], score:floor, envelope:[floor[0],upper[1]]
            };
        }
        const v=optimum(32n), fine=optimum(68n);
        const baseline=maximum(worst(rat(0n)),worst(rat(1n)));
        const D=1n<<32n;
        // Distribute responsive slots across the four roots. Every table
        // reserves two paid requests per root, each costing at most two.
        function balanced(count) {
            const slots=[0n,1n,2n,3n].map(i => count/4n + (i<count%4n ? 1n : 0n));
            if (slots.some(s=>s<0n || s>2n*D)) throw new Error("count");
            const amounts=[...new Set([0n,D,...slots.map(t=>t%D)])].sort(
                (a,b)=>a<b ? -1 : a>b ? 1 : 0
            );
            const laws=[];
            const replay=[0n,0n,0n,0n];
            for (let j=1;j<amounts.length;j++) {
                const x=amounts[j-1], w=amounts[j]-x;
                const pattern=slots.map(k=>k/D + (x<k%D ? 1n : 0n));
                pattern.forEach((k,i)=>{ replay[i]+=w*k; });
                if (pattern.some(k=>k<0n || k>2n)) throw new Error("infeasible");
                laws.push([Number(w),pattern.map(Number)]);
            }
            if (replay.some((k,i)=>k!==slots[i])) throw new Error("ticket mismatch");
            const score=p => times(slots.map(k=>value(p,rat(k,2n*D))).reduce(plus),rat(1n,4n));
            return {count:Number(count), laws, result:minimum(score(lo),score(hi))};
        }
        let improved=balanced(8n*v.tickets);
        const middle=down(fine.width[0]*8n*D,S);
        for (let k=middle;k<=middle+1n && k<=8n*D;k++) {
            const candidate=balanced(k);
            if (candidate.result[0]>improved.result[0]) improved=candidate;
        }
        const gap=diff(fine.envelope,improved.result);
        if (gap[1]<0n || gap[1]>S/(10n**10n)) throw new Error("rounding");
        return {
            reliability_percent:[Number(x),Number(y)], optimum:v.method,
            responsive_tickets:Number(v.tickets),
            continuous_share:enclose(fine.width),
            continuous_value:enclose(fine.envelope), actual:enclose(v.score),
            static:enclose(worst(rat(0n))), responsive:enclose(worst(rat(1n))),
            over_better_pure:enclose(diff(v.score,baseline)),
            balanced_total:improved.count, balanced_law:improved.laws,
            balanced_value:enclose(improved.result),
            balanced_rounding_upper:enclose(gap)[1]
        };
    }
    return {
        denominator:"10000000000000000", tickets:2**32,
        switch:enclose(threshold), twice_inner_derivative_lower:enclose(benefit)[0],
        trials:[[50n,100n],[55n,70n],[57n,76n],[60n,100n],[52n,58n]].map(
            ([a,b])=>scenario(a,b)
        )
    };
}

console.log(JSON.stringify(reliabilityStudy(), null, 2));
