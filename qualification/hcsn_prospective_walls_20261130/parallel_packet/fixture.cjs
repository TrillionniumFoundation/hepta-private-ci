const {prepare, receiver} = require('../bit_channel/study.cjs');
const manifest = require('../direct_packet/sources.json');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const [dataDir, output] = process.argv.slice(2);
const corpora = {};
for (const [name, parts] of Object.entries(manifest)) {
  function read(part) {
    const raw = fs.readFileSync(path.join(dataDir, `${name}_${part}.ts`));
    const oid = crypto.createHash('sha1').update(`blob ${raw.length}\0`).update(raw).digest('hex');
    if (oid !== parts[part].sha) throw Error(`hash mismatch on ${name} ${part}`);
    return raw.toString('utf8');
  }
  const {train, test, labels} = prepare(read('TRAIN'),read('TEST'));
  const pack = rows => ({x:rows.map(s=>s.x), y:rows.map(s=>s.y)});
  corpora[name] = {train:pack(train),test:pack(test),classes:labels};
}
fs.writeFileSync(output,JSON.stringify({corpora,features:Object.fromEntries(['physical','plain'].map(arm=>[arm,receiver(arm).map(row=>row.slice(1))]))}));
