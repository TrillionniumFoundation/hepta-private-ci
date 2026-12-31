'use strict';
// Use after meta_export.py via a binary pipe. The unmodified emitter always writes the neutral parent.
const fs=require('node:fs'),a=require('node:assert/strict'),h=require('node:crypto');
const verify=require('./meta_rebuild.cjs');
const trace=require('./meta_physical.json');
const buf=fs.readFileSync(0);
a.deepEqual(verify(buf,trace),require('./meta_rebuild.json'));
a.equal(h.createHash('sha256').update(buf).digest('hex'),trace.rounds.at(-1).final);
process.stdout.write(buf);
