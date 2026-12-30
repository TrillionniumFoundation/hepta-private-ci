'use strict'
// The child head is the actual F32 array. Only the two-event F64 score and
// motor words are evaluated here. No waveform, pixels, Q24 or HIA runtime.
function need(ok) {
  if (!ok) throw new Error('invalid symbol or model')
}

function bits(v) {
  let b = 0
  for (; v !== 0; v >>>= 1) b += v & 1
  return b
}

// Same two-state dynamics as stem.advance. RMS-normalized first drives are
// 0 and 0.8. Both second drives are zero. Query gain depends on Hamming distance.
function axis(x) {
  let b = .5, a = .5
  for (const drive of [x, 0]) {
    const y = .825 - drive, r = Math.exp(-y), d = -Math.expm1(-y)
    const call = d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r)) +
                 (640/3711)*(y*r**4-d)
    const put = (1+3*y)*Math.exp(-3*y)
    const h = (.625+.5*y)*r*r, rate = .5+h, eq = .5/rate
    const steady = (3*Math.max(0,Math.min(1,call))+9*put+4*eq*h)/16
    const t = .35, delta = Math.abs(rate-.75)*t
    const g = .1875*h*t*Math.exp(-Math.min(rate,.75)*t)*(-Math.expm1(-delta))/delta
    b += -Math.expm1(-.75*t)*(steady-b)+g*(a-eq)
    a += -Math.expm1(-rate*t)*(eq-a)
  }
  return 6*(b-.375)
}

function motor(raw) {
  need(raw.byteLength === 102400)
  const head = new DataView(raw.buffer, raw.byteOffset, raw.byteLength)
  const out = Array.from({length:128}, () => Array(20).fill(0))
  const hit = axis(.8), miss = axis(0)
  let margin = Infinity
  for (let m = 0; m < 10; m++) {
    const cols = Array.from({length:128}, (_, j) => {
      const w = Array.from({length:20}, (_, i) =>
        head.getFloat32(4*((m*20+i)*128+j), true))
      const offset = miss*w.reduce((a,b) => a+b)
      return w.map(x => (offset+(hit-miss)*x)/Math.sqrt(38))
    })
    for (let j = 0; j < 128; j++) {
      const score = Array(20).fill(0)
      for (let k = 0; k < 128; k++) {
        const g = 1/(1+128**(2*bits(j^k)-1))
        for (let i = 0; i < 20; i++) score[i] += g*cols[k][i]
      }
      for (let i = 0; i < 20; i++) {
        need(Math.abs(score[i]) > .94 && Math.abs(score[i]) < 1.06)
        margin = Math.min(margin,Math.abs(score[i]))
        if (score[i] > 0) out[j][i] |= 1 << m
      }
    }
  }
  return {out, marginPPM:Math.floor(margin*1000000)}
}

// Independent cross-check against the literal authoring files. No Python eval.
function authoring(alphabet) {
  const glyphs = Object.create(null)
  for (const line of alphabet.split('\n')) {
    const m = line.match(/^    (['"])(.+?)\1: '([ 0-9a-f]*)',$/)
    if (m) glyphs[m[2] === '\\'+'\\' ? '\\' : m[2]] = m[3]
  }
  need(Object.keys(glyphs).length === 100)
  const lower = c => glyphs[c].replace(/[0-9a-f]{2}/g,
    token => (parseInt(token,16)+3).toString(16).padStart(2,'0'))
  Object.assign(glyphs, {
    'É':lower('E')+' 6390', 'á':glyphs.a+' 6491', 'é':glyphs.e+' 6491',
    'ø':glyphs.o+' 2dc4', 'ć':glyphs.c+' 6491', 'ė':glyphs.e+' 7172828171',
    'Š':lower('S')+' 4073a0', 'š':glyphs.s+' 4174a1'
  })
  const cells = []
  for (const [c,s] of Object.entries(glyphs)) {
    const j = c.charCodeAt(0) < 127 ? c.charCodeAt(0) : 1+'青贝宁知松ÉáéøćėŠš'.indexOf(c)
    need(j > 0 && j < 127 && !cells[j])
    const words = []
    if (s) for (const stroke of s.split(' ')) {
      need(stroke.length >= 4 && stroke.length%2 === 0)
      for (let i=0; i<stroke.length; i+=2)
        words.push(512+(i ? 256 : 0)+parseInt(stroke.slice(i,i+2),16))
    }
    need(words.length <= 18)
    while (words.length < 18) words.push(0)
    const gray = j ^ (j >> 1)
    words.push(512+j+128*(bits(j&85)%2)+256*(bits(j&42)%2),
               768+gray+128*(bits(gray)%2))
    cells[j] = {label:c, words}
  }
  return cells
}

function segments(ink) {
  const edges = new Set()
  let last = -1
  for (const word of ink) {
    if (!word) break
    const p = word & 255
    if (word & 256) {
      need(last >= 0 && last !== p)
      edges.add(256*Math.min(last,p) + Math.max(last,p))
    }
    last = p
  }
  return [...edges].sort((a,b) => a-b)
}

function codebook(raw, alphabet) {
  const {out, marginPPM} = motor(raw)
  const check = authoring(alphabet)
  const cells = []
  for (let j=0; j<128; j++) {
    const x = out[j]
    if (!check[j]) { need(x.every(v => !v)); continue }
    need(x.every((w,i) => w === check[j].words[i]))
    const ink = x.slice(0,18)
    const tone = [0,3,6].map(i => (x[18]>>i)&7)
    const touch = Array.from({length:8},(_,i) => (x[19]>>i)&1)
    cells.push({label:check[j].label, ink, svg:segments(ink), tone, touch})
  }
  need(cells.length === 108)
  return {cells, marginPPM}
}

module.exports = {codebook, segments}
