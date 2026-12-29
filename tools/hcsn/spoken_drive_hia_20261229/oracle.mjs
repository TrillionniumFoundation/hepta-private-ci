// Independent 83-bit rational reference, no audio or native dependencies.
import { createHash } from 'node:crypto';

function vectors() {
  const U = 256n * (12n << 20n) ** 2n;
  const D = (6n << 20n) ** 2n;
  const R = 1n << 27n;
  const H = 147456n;
  const gaps = [0n, 1n, H-1n, H, H+1n, 2n*H-1n, 2n*H, 2n*H+1n,
                3n*H-1n, 3n*H, 3n*H+1n, D-H-1n, D-H, D-H+1n, D-1n, D, D+1n, U-1n, U];
  const data = new Uint8Array(6112 * 360);
  const view = new DataView(data.buffer);
  let pos = 0;
  function put(dist) {
    for (const d of dist) {
      view.setBigUint64(pos, d, true);
      pos += 8;
    }
    for (let j = 0; j < 10; ++j) {
      let own = U, rival = U;
      for (let i = 0; i < 40; ++i) {
        if ((i >> 2) === j) {
          if (dist[i] < own) own = dist[i];
        } else if (dist[i] < rival) rival = dist[i];
      }
      const delta = rival - own;
      const value = delta < 0n ? -delta : delta;
      const product = value * R;
      const magnitude = value >= D ? R : product/D + (2n*(product%D) >= D ? 1n : 0n);
      view.setInt32(pos, Number(delta < 0n ? -magnitude : magnitude), true);
      pos += 4;
    }
  }
  for (let j = 0; j < 40; ++j) for (const gap of gaps) {
    const d = new Array(40).fill(gap);
    d[j] = 0n;
    put(d);
    put(d.map(x => x + U - gap));
    d[j ^ 1] = 0n;
    put(d);
    d[(j + 4) % 40] = 0n;
    put(d);
  }
  let state = 177n;
  function draw(span) {
    state = 48271n * state % 2147483647n;
    const hi = state << 31n;
    state = 48271n * state % 2147483647n;
    return (hi + state) % (span + 1n);
  }
  for (let round = 0; round < 256; ++round) for (const span of [U, 2n*D, D/256n, 2n*H]) {
    const d = Array.from({length:40}, () => draw(span));
    put(d);
    put(d.map((_,i) => d[i^3]));
    put([...d.slice(4), ...d.slice(0,4)]);
  }
  if (pos !== data.length) throw new Error("probe extent");
  return data;
}

const digest = createHash('sha256').update(vectors()).digest('hex');
if (digest !== 'ce8ff8a363a4eee7057d6a041f9560fcb2149b08b99a076cae12e784fca5cf5a') throw new Error("probe mismatch");
console.log(digest);
