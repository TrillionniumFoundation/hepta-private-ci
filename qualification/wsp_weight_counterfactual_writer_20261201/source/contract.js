"use strict";
// Pure integer/byte contract. No filesystem, network, tools, models or randomness.
function wf_assert(ok, message) { if (!ok) throw new Error(message); }
function wf_integer(x, bound) {
  return typeof x === "number" && Number.isSafeInteger(x) &&
    !Object.is(x, -0) && Math.abs(x) <= bound;
}
function wf_shape(a, rows, cols, bound) {
  return Array.isArray(a) && a.length === rows &&
    a.every(row => Array.isArray(row) && row.length === cols &&
      row.every(x => wf_integer(x, bound)));
}
function wf_utf8(s) {
  wf_assert(typeof s === "string", "text required");
  const out = [];
  for (const ch of s) {
    const cp = ch.codePointAt(0);
    wf_assert(!(cp >= 0xd800 && cp <= 0xdfff), "unpaired surrogate");
    if (cp < 0x80) out.push(cp);
    else if (cp < 0x800) out.push(0xc0 | (cp >> 6), 0x80 | (cp & 63));
    else if (cp < 0x10000) out.push(0xe0 | (cp >> 12), 0x80 | ((cp >> 6) & 63), 0x80 | (cp & 63));
    else out.push(0xf0 | (cp >> 18), 0x80 | ((cp >> 12) & 63), 0x80 | ((cp >> 6) & 63), 0x80 | (cp & 63));
  }
  return out;
}
function wf_canonical(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(wf_canonical).join(",") + "]";
  return "{" + Object.keys(value).sort().map(k => JSON.stringify(k) + ":" + wf_canonical(value[k])).join(",") + "}";
}
function wf_q256_word(q) {
  wf_assert(wf_integer(q, 4096), "coefficient must be an integer q/256, |q|<=4096");
  if (q === 0) return 0; // canonical positive zero, not an observed hardware forward
  const magnitude = Math.abs(q);
  let bits = 0, temporary = magnitude;
  while (temporary > 0) { bits += 1; temporary = Math.floor(temporary / 2); }
  const exponent = bits - 1 - 8;
  const mantissa = magnitude * 2 ** (24 - bits) - 2 ** 23;
  return (((q < 0 ? 0x80000000 : 0) | ((exponent + 127) << 23) | mantissa) >>> 0);
}
function wf_word_bytes(words) {
  const out = [];
  for (const w of words) {
    wf_assert(wf_integer(w, 0xffffffff) && w >= 0, "u32 required");
    out.push(w & 255, (w >>> 8) & 255, (w >>> 16) & 255, (w >>> 24) & 255);
  }
  return out;
}
function wf_head_words(head) {
  wf_assert(wf_shape(head, 2, 7, 4096), "head shape/domain");
  return head.flat().map(wf_q256_word);
}
function wf_nonhead_words(task) {
  return [...task.W1.flat(), ...task.b1, ...task.W2.flat(), ...task.b2]
    .map(value => wf_q256_word(256 * value));
}
function wf_same(a, b) { return wf_canonical(a) === wf_canonical(b); }
function wf_validate_task(task) {
  wf_assert(task.schema === "wsp-counterfactual-readout-task-v1", "task schema");
  wf_assert(typeof task.instance_id === "string" && /^[0-9a-f]{4}$/.test(task.instance_id), "anonymous ID");
  wf_assert(wf_shape(task.W1, 3, 3, 1), "W1");
  wf_assert(wf_shape(task.W2, 6, 3, 1), "W2");
  wf_assert(wf_same(task.b1, [0,0,0]) && wf_same(task.b2, [0,0,0,0,0,0]), "zero fixed biases");
  wf_assert(wf_shape(task.head_q256, 2, 7, 4096), "original readout");
  wf_assert(wf_same(task.domain, [[0,0,0],[0,0,1],[0,1,0],[0,1,1],[1,0,0],[1,0,1],[1,1,0],[1,1,1]]), "exact ordered domain");
  wf_assert(wf_same(task.target, {operator:"XOR", input_indices:[0,2], output_order:["1-t","t"]}), "target contract");
  wf_assert(wf_same(task.input_names, ["x1","x2","x3"]), "physical inputs");
  // No hidden family identity or labels enter this public task validator.
  return true;
}
function wf_increment(ledger, key, cap, amount = 1) {
  const next = (ledger[key] || 0) + amount;
  wf_assert(Number.isSafeInteger(next) && next <= cap, "work cap: " + key);
  ledger[key] = next;
}
