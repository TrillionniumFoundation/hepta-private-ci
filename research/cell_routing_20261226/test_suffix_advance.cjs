const test = require("node:test")
const assert = require("node:assert/strict")
const {advance} = require("./suffix_advance.cjs")
const states = ["m1", "m2", "m3"]
const digest = "c".repeat(64)
const q = {format: "suffix-exact-next-v1", step: 0, batch: "b", challenge: "ch", rows: [[1, []]]}

function packets(request, choose) {
  return ["en-US", "fr-FR", "it-IT"].map((source, pos) => {
    const header = {source, query: digest, state: states[pos], step: request.step,
      count: request.rows.length, batch: "b", challenge: "ch", format: request.format}
    const data = []
    function put(value) {
      while (value >= 128n) {
        data.push(Number((value & 127n) | 128n))
        value >>= 7n
      }
      data.push(Number(value))
    }
    for (const [id] of request.rows) {
      const [a, b, scores] = choose(pos, id)
      for (const n of [a, b, ...scores]) put(n)
    }
    return Buffer.concat([Buffer.from(JSON.stringify(header) + "\n"), Buffer.from(data)])
  })
}

function plain() {
  return [1n, 30n, new Array(30).fill(1n)]
}

test("ordered tie and eight-symbol completion", () => {
  let r = q
  for (let i = 0; i < 8; i++) {
    const v = advance(r, states, digest, packets(r, plain))
    assert.equal(v.ties, 1)
    if (i === 7) assert.deepEqual(v.done, [[1, new Array(8).fill(0)]])
    else assert.equal(v.done.length, 0)
    r = v.next
  }
  assert.equal(r.rows.length, 0)
})

test("large denominators, sub-ULP difference and terminal", () => {
  const huge = 1n << 800n
  const r = {...q, rows: [[1, []], [2, []]]}
  const reply = packets(r, (pos, id) => {
    const y = new Array(30).fill(1n)
    y[0] = huge
    y[id === 1 ? 29 : 7] = huge + 1n
    return [1n, 3n*huge+BigInt(pos), y]
  })
  const v = advance(r, states, digest, reply)
  assert.deepEqual(v.done, [[1, [29,255,255,255,255,255,255,255]]])
  assert.deepEqual(v.next.rows, [[2,[7]]])
  assert.equal(v.ties, 0)
})

test("binding, order, length and impossible total", () => {
  const p = packets(q, plain)
  const run = (s, digest0, packets0) => advance(q, s, digest0, packets0)
  assert.throws(() => run(states, digest, p.slice(1)), /batch/)
  assert.throws(() => run(states, digest, p.slice().reverse()), /version/)
  assert.throws(() => run(states.slice().reverse(), digest, p), /version/)
  assert.throws(() => run(states, "d".repeat(64), p), /version/)
  assert.throws(() => run(states, digest, [...p.slice(0,2), p[2].subarray(0,-1)]), /short/)
  const extended = Buffer.concat([p[2], Buffer.from([1])])
  assert.throws(() => run(states, digest, [...p.slice(0,2),extended]), /trailing/)
  assert.throws(() => run(states, digest, packets(q, () => [1n,29n,plain()[2]])), /upper/)
  assert.throws(() => run(states, digest, packets(q, () => [0n,31n,plain()[2]])), /nonpositive/)
})
