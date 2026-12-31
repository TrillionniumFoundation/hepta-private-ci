// Independent arithmetic check for a proposed binary64 score tail. No HIA or model input.
function check() {
    const data = new DataView(new ArrayBuffer(8));
    function bits(number) {
        data.setFloat64(0, number, true);
        return data.getBigUint64(0, true);
    }
    function positive(q) {
        if (!(q>0n && q<=(1n<<40n))) throw Error('Q40 domain');
        let exponent = 1023n;
        while (q < (1n<<40n)) {
            --exponent;
            q <<= 1n;
        }
        return (exponent<<52n) | ((q-(1n<<40n))<<12n);
    }
    function decay(age) {
        if (age < 1023) return BigInt(1023-age)<<52n;
        if (age <= 1074) return 1n << BigInt(1074-age);
        return 0n;
    }
    function argmax(a) {
        let best=0;
        for (let j=1; j<a.length; ++j) if (a[j] > a[best]) best=j;
        return best;
    }
    const totals = {intervals:0,cases:0,q40_inexact:0,binary64_inexact:0,decisions_changed:0,
                    max_abs_error:0};
    for (let l=0;l<=15;++l) for(let u=l;u<=15;++u) {
        ++totals.intervals;
        const S=1n<<20n;
        const c=BigInt(((3<<(18-l))+(3<<(18-u)))>>1);
        const bias=3n<<BigInt(17-l);
        for (const pulse of [0,1,2]) for (let t=0;t<=(pulse?1075:0);++t) {
            ++totals.cases;
            const q=pulse? S>>BigInt(Math.min(21,t)) : 0n;
            const scores=[pulse===1?q*S:0n,pulse===2?q*S:0n,c*S,bias*S+q*(S>>1n)];
            const tail=(t>20 && t<=53+l) ? 1n<<BigInt(53+l-t) : 0n;
            const actual=[pulse===1?decay(t):0n,pulse===2?decay(t):0n,positive(scores[2]),
                          positive(scores[3])+tail];
            const target=[pulse===1?2**(-t):0,pulse===2?2**(-t):0,
                          0.375*(2**(-l)+2**(-u)),0.375*2**(-l)+(pulse?2**(-t-1):0)];
            const error=Math.max(...target.map((v,i)=>Math.abs(v-Number(scores[i])*2**(-40))));
            if(error>0) ++totals.q40_inexact;
            totals.max_abs_error=Math.max(totals.max_abs_error,error);
            if(target.some((v,i)=>bits(v)!==actual[i])) ++totals.binary64_inexact;
            if(argmax(scores)!==argmax(target)||argmax(actual)!==argmax(target)) ++totals.decisions_changed;
        }
    }
    if(totals.binary64_inexact || totals.decisions_changed || totals.max_abs_error!==2**(-21))
        throw Error(JSON.stringify(totals));
    return totals;
}
console.log(JSON.stringify(check(),null,1));
