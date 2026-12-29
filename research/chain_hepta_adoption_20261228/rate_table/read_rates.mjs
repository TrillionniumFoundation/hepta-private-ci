// Cross-language reader for HRQ1. External expected configuration is required.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { strict as assert } from "node:assert";

const limit = (1n << 128n) - 1n;
const hash = x => createHash("sha256").update(x).digest("hex");
const domain = Buffer.from("hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1");

export function restore(bytes, expected) {
  assert.ok(Buffer.isBuffer(bytes) && bytes.length >= 142);
  assert.equal(bytes.subarray(0,4).toString("hex"), "48525131");
  const tag = bytes[4], width = 1 + bytes[5];
  assert.ok(tag <= 5);
  assert.equal(bytes.subarray(110,142).toString("hex"), expected);
  const metadata = bytes.subarray(6,110);
  for (const start of [0,32,64]) {
    assert.ok(metadata.subarray(start,start+32).some(x => x !== 0));
  }
  assert.ok(metadata.readBigUInt64BE(96) > 0n);
  const words = [];
  let pos = 142;
  const octet = () => { assert.ok(pos < bytes.length); return bytes[pos++]; };
  function block(size, bits) {
    assert.ok(bits <= 129 && size <= 256);
    const pad = (8 - ((size * bits) % 8)) % 8;
    let offset = 8*pos;
    const at = () => {
      assert.ok(offset < 8 * bytes.length);
      const bit = (bytes[offset >> 3] >> (7 - (offset & 7))) & 1;
      offset++;
      return BigInt(bit);
    };
    for (let i=0; i<pad; i++) assert.equal(at(),0n);
    const result = [];
    for (let i = 0; i < size; ++i) {
      let word = 0n;
      for (let j=0; j<bits; j++) word = 2n * word + at();
      result.push(word);
    }
    pos = offset / 8;
    return result;
  }
  if (tag === 0) words.push(...block(width,128));
  if (tag === 1) words.push(...Array(width).fill(block(1,128)[0]));
  if (tag === 2) {
    while (words.length < width) {
      const count = octet()+1;
      assert.ok(count + words.length <= width);
      words.push(...Array(count).fill(block(1,128)[0]));
    }
  }
  if (tag === 3) {
    const n = octet()+1;
    assert.ok(n <= width);
    const dictionary = block(n,128);
    for (const i of block(width,Math.ceil(Math.log2(n)))) {
      assert.ok(i < n);
      words.push(dictionary[Number(i)]);
    }
  }
  if (tag >= 4) {
    while (words.length < width) {
      const count = octet()+1, bits = octet();
      assert.ok(count + words.length <= width && bits <= (tag === 4 ? 128 : 129));
      for (let x of block(count, bits)) {
        if (tag === 5) {
          const last = words.at(-1) ?? 0n, older = words.at(-2) ?? 0n;
          let predict = older === 0n ? last : (last*last)/older;
          if (predict > limit) predict = limit;
          x = predict + ((x & 1n) ? -(x+1n)/2n : x/2n);
        }
        assert.ok(x>=0n && x<=limit);
        words.push(x);
      }
    }
  }
  assert.equal(width, words.length);
  assert.equal(pos, bytes.length);
  const count = Buffer.alloc(8);
  count.writeBigUInt64BE(BigInt(width));
  const raw = Buffer.from(words.map(x => x.toString(16).padStart(32,"0")).join(""),"hex");
  assert.equal(hash(Buffer.concat([domain, metadata, count, raw])),expected);
  return raw;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const rows = JSON.parse(readFileSync(0,"utf8"));
  const results = rows.map(({file,pin}) => {
    const bytes = readFileSync(file);
    const body = restore(bytes,pin);
    return [bytes[4],bytes.length,hash(bytes),body.toString("hex")];
  });
  process.stdout.write(JSON.stringify(results));
}
