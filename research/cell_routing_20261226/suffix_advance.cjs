// Select one exact symbol per open request. No file or model access.
function advance(request, states, queryDigest, packets) {
  const ensure = (ok, why) => {
    if (!ok) throw new Error(why)
  }
  const order = ["en-US", "fr-FR", "it-IT"]
  ensure(request.format === "suffix-exact-next-v1" &&
    Number.isInteger(request.step) && request.step >= 0 && request.step < 8 &&
    packets.length === 3 && states.length === 3 && /^[0-9a-f]{64}$/.test(queryDigest), "batch")
  function source(bytes, pos) {
    const newline = bytes.indexOf(10)
    ensure(newline >= 1 && newline < 1024, "header")
    const head = JSON.parse(String.fromCharCode(...bytes.slice(0, newline)))
    ensure(head.source === order[pos] && head.state === states[pos] &&
      head.step === request.step && head.batch === request.batch &&
      head.challenge === request.challenge && head.query === queryDigest &&
      head.count === request.rows.length && head.format === request.format, "source version")
    let at = newline + 1
    function take() {
      let value = 0n
      for (let k = 0; k < 512; k++) {
        ensure(at < bytes.length, "short reply")
        const byte = bytes[at++]
        value |= BigInt(byte & 127) << BigInt(7 * k)
        if (byte < 128) {
          ensure(byte > 0, "nonpositive or overlong")
          return value
        }
      }
      throw new Error("value width")
    }
    return {
      read() {
        const a = take()
        const b = take()
        const scores = Array.from({length: 30}, take)
        const mass = scores.reduce((u, v) => u + v, 0n)
        ensure(a * mass <= b, "probability upper bound")
        return {a, b, scores}
      },
      exhausted: () => at === bytes.length
    }
  }
  const inputs = packets.map(source)
  const next = []
  const done = []
  let ties = 0
  let prev = -1
  for (const [id, history] of request.rows) {
    ensure(Number.isSafeInteger(id) && id > prev && history.length === request.step &&
      history.every(x => Number.isInteger(x) && x >= 0 && x < 29), "request order")
    prev = id
    const experts = inputs.map(x => x.read())
    const factors = experts.map((s, i) => s.a * experts[(i+1)%3].b * experts[(i+2)%3].b)
    const score = Array.from({length: 30}, (_, y) =>
      experts.reduce((v, s, i) => v + s.scores[y] * factors[i], 0n))
    const max = score.reduce((a, b) => a < b ? b : a)
    const token = score.indexOf(max)
    if (score.lastIndexOf(max) !== token) ties++
    const tail = [...history, token]
    if (token === 29 || tail.length === 8) {
      while (tail.length < 8) tail.push(255)
      done.push([id, tail])
    } else {
      next.push([id, tail])
    }
  }
  ensure(inputs.every(x => x.exhausted()), "trailing data")
  return {next: {...request, rows: next, step: request.step + 1}, done, ties}
}

if (typeof module !== "undefined") module.exports = {advance}
