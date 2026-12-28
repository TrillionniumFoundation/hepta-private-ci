// Integer checks on all weight vectors and deterministic boundary panels.
// Run in an ECMAScript module host. All arithmetic stays below 2^53.
function verify() {
    const combinations = []
    function expand(width, prefix, left) {
        if (width === 1) {
            combinations.push([...prefix, left])
            return
        }
        for (let x = 0; x <= left; x++) {
            expand(width - 1, [...prefix, x], left - x)
        }
    }
    expand(6, [], 6)
    if (new Set(combinations.map(w => w.join(","))).size !== 462) throw Error("grid")
    const result = {points: combinations.length, pairs: 0, radius2: 0, cases: 0, max: 0}
    for (const w of combinations) {
        for (const v of combinations) {
            const d = v.reduce((a, x, i) => a + (x - w[i]) ** 2, 0)
            if (d > 72) throw Error("distance")
            result.pairs++
            result.radius2 = Math.max(result.radius2, d)
        }
    }
    for (const n of [0, 1, 2, 34, 71, 72, 336, 504, 1152, 2016]) {
        const panel = Array.from({length: n}, (_, i) => [
            Array.from({length: 6}, (_, j) => ((i + j * 32) ** 3 + 53*j*(i + 1) + 5351) % 1025),
            (i * 17 % 29) % 2
        ])
        const raw = Array(6).fill(0)
        const pairs = Array.from({length: 6}, () => Array(6).fill(0))
        for (const [p, y] of panel) {
            for (let i = 0; i < 6; i++) {
                raw[i] += (p[i] - 1024*y) ** 2
                for (let j = i+1; j < 6; j++) pairs[i][j] += (p[i] - p[j]) ** 2
            }
        }
        for (const w of combinations) {
            let score = 0
            for (let i = 0; i < 6; i++) {
                score += 6*w[i]*raw[i]
                for (let j = i+1; j < 6; j++) score -= w[i]*w[j]*pairs[i][j]
            }
            const direct = panel.reduce((s, [p, y]) =>
                s + (w.reduce((a, x, i) => a + x*p[i], 0) - 6144*y) ** 2, 0)
            if (!Number.isSafeInteger(score) || score !== direct) throw Error("mismatch")
            result.cases++
            result.max = Math.max(score, result.max)
        }
    }
    return result
}

console.log(JSON.stringify(verify()))
