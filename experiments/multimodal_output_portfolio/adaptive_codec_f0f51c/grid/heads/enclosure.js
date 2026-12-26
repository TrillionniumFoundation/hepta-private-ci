// Independent fixed-point check of the responsive portfolio example.
// Run in a JavaScript implementation with BigInt support.
function responseEnclosure() {
    const scale = 10n ** 35n;
    function floor(x, y) {
        return x >= 0n ? x / y : -((-x + y - 1n) / y);
    }
    function ceil(x, y) {
        return -floor(-x, y);
    }
    function ratio(x, y) {
        return [floor(x * scale, y), ceil(x * scale, y)];
    }
    function add([a,b], [c,d]) {
        return [a+c, b+d];
    }
    function sub([a,b], [c,d]) {
        return [a-d, b-c];
    }
    function product([a,b], [c,d]) {
        const p = [a*c, a*d, b*c, b*d];
        p.sort((x,y) => x < y ? -1 : x === y ? 0 : 1);
        return [floor(p[0], scale), ceil(p[3], scale)];
    }
    function average(a, b, p=1n, n=2n) {
        return add(product(a, ratio(p,n)), product(b, ratio(n-p,n)));
    }
    const one = ratio(1n,1n);
    const T = x => product(x, sub(one,x));
    const derivative = x => sub(one, add(x,x));

    function utility(m) {
        if (m < 0n || m > 160n) throw new Error("expense");
        // R = m/640, so 0 <= 4R <= 1. First omitted term <= 1/41! < 1/scale.
        let value = one;
        for (let i = 40n; i > 0n; --i) {
            value = sub(one, product(ratio(m,160n*i), value));
        }
        return product(ratio(1n,4n), sub(one, [value[0]-1n, value[1]+1n]));
    }
    const base = utility(24n);
    const paid = reward => average(utility(reward), utility(19n), 7n,8n);
    const rules = [
        ["voice",86n,14n], ["text",14n,126n], ["responsive",86n,126n]
    ].map(([name,a,b]) => [
        name, average(paid(a),paid(b),17n,18n), average(paid(b),paid(a),17n,18n)
    ]);

    function outward([lo,hi]) {
        const x = Number(floor(lo,10n**19n));
        const y = Number(ceil(hi,10n**19n));
        if (!Number.isSafeInteger(x) || !Number.isSafeInteger(y) || y-x > 1) {
            throw new Error("insufficient precision");
        }
        return [x,y];
    }

    function candidate(k) {
        const x = average(base,rules[k][1]);
        const y = average(base,rules[k][2]);
        const h = average(T(x),T(y));
        const slopes = rules.slice(0,k+1).map(([name,a,b]) => {
            const interior = average(
                product(derivative(x), sub(a,base)),
                product(derivative(y), sub(b,base))
            );
            return [name, product(derivative(h), interior)];
        });
        const marginal = slopes[k][1][0];
        if (marginal <= 0n || slopes.slice(0,k).some(row => row[1][1] >= marginal)) {
            throw new Error("candidate not supported");
        }
        return [T(h), Object.fromEntries(slopes.map(([n,v]) => [n,outward(v)]))];
    }
    const [full, fullSlopes] = candidate(2);
    const [fixed, staticSlopes] = candidate(1);
    if (full[0] <= fixed[1]) throw new Error("no strict separation");
    return {
        scale: 1e16, stop: outward(T(T(base))),
        full: outward(full), static: outward(fixed),
        difference: outward(sub(full,fixed)),
        full_slopes: fullSlopes, static_slopes: staticSlopes
    };
}

console.log(JSON.stringify(responseEnclosure(), null, 2));
