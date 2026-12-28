function checkTransfer(read) {
    const index = read('reg124_frozen');
    const results = index.parts.flatMap(([name]) => read(name.slice(0, -5)));
    const truth = Array.from(read('reg124_t').labels, Number);
    const base = ['parent', 'qwen', 'domain', 'global', 'polarity_domain', 'knn15', 'rank', 'logistic', 'extra_trees'];
    const matrix = {...read('reg124_rules').actions, ...read('reg124_stats').actions};
    if (truth.length !== 1026 || results.length !== 10626 ||
        truth.some(x => x !== 0 && x !== 1) || Object.keys(matrix).length !== 12) throw Error('size');
    const routes = {};
    for (const name of [...base, 'vote', 'no_margin', 'no_tag']) {
        const bits = BigInt('0x' + matrix[name]).toString(2).slice(1);
        if (bits.length !== results.length) throw Error('route');
        routes[name] = bits.slice(0, truth.length);
    }
    const tally = {};
    let same = 0, different = 0;
    for (const [i, label] of truth.entries()) {
        const [p, , q] = results[i];
        if (p === q) same += Number(label === p);
        else different++;
        if (+routes.parent[i] !== 0 || +routes.qwen[i] !== Number(p !== q)) throw Error('reference');
        for (const [k, bits] of Object.entries(routes)) {
            if (p === q && bits[i] === '1') throw Error('switch');
            const y = bits[i] === '1' ? q : p;
            const match = y === label;
            const varied = routes.vote[i] !== bits[i];
            const row = tally[k] ||= [0,0,0,0,0];
            row[0] += +bits[i];
            row[1] += Number(match && p !== q);
            row[2] += Number(match);
            row[3] += Number(varied && !match);
            row[4] += Number(varied && match);
        }
    }
    const max = Math.max(...base.map(k => tally[k][2]));
    const delta = tally.vote[2] - max;
    const best = base.filter(k => tally[k][2] === max);
    return {agree_hits:same, best, delta, diff:different, n:truth.length, passed:different>0 && delta>0,
        results:Object.fromEntries(Object.keys(tally).sort().map(k => [k,tally[k]]))};
}

const fs = require('node:fs');
const out = checkTransfer(name => JSON.parse(fs.readFileSync(name + '.json', 'utf8')));
process.stdout.write(JSON.stringify(out) + '\n');
