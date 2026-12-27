import { readFileSync } from 'node:fs';
import { resolve,join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const root=resolve(process.argv[2]);
const pins={
  "paired_admission.mjs": "48179fe60d17168b575f86bfc852eff3ddee0d9d",
  "rollout.mjs": "348fc26c938f93692ada509e6195058214a072b5",
  "test_paired_admission.mjs": "1f5b29ceb54e434a71cd110cb0f98f9af9984dcf",
  "test_rollout.mjs": "23aa3684d1753ef95e9d1427f4cfddce83a8b620"
};
for (const [file,pin] of Object.entries(pins)) {
  const data=readFileSync(join(root,file));
  const id=createHash('sha1').update('blob '+data.length+'\0').update(data).digest('hex');
  if (id!==pin) throw Error('wrong version of '+file);
}
const use = name=>import(pathToFileURL(join(root,name)).href);
await use('test_paired_admission.mjs');
await use('test_rollout.mjs');
const {joint,upper}=await use('paired_admission.mjs');
const {qualify}=await use('rollout.mjs');
const packed=readFileSync(0,'utf8').trim();
const saved=JSON.parse(readFileSync(new URL('./arrival_wait.json',import.meta.url),'utf8'));

// Independently check a Python run against the two public Chain modules.
function verify(text,frozen,qualify,joint,upper) {
  function requireIt(ok) {
    if (!ok) throw Error('arrival evidence mismatch');
  }
  const same=(a,b)=>requireIt(JSON.stringify(a)===JSON.stringify(b));
  requireIt(/^[0-9a-f]{17280}$/.test(text));
  const bits = text.match(/../g).map(x=>parseInt(x,16));
  const sequence = [0,1,2,3,4,5,6,7];
  const ends = [0,232,452,665,864];
  const ret = [];
  for (const dim of [6,10]) {
    const table = sequence.map(id=>Array.from({length:864},(_,i)=>
      Array.from({length:dim},(_,j)=>(bits[10*i+10-dim+j]>>id)&1)));
    const r = frozen[dim];
    const counts = part=>part.map(z=>Array.from({length:dim},(_,j)=>z.reduce((s,t)=>s+t[j],0)));
    const v = counts(table);
    same(v,r.counts);
    const original = qualify([null,...v.slice(1)]);
    const chain = joint(sequence,[null,...table.slice(1)]);
    same(original.count,r.nonempty.feasible);
    same(original.raw,r.nonempty.raw);
    same(original.bad,r.chain.bad_edges);
    same([chain.pass,chain.evidence,chain.declines,chain.worst,chain.accepted],
         [r.chain.passes,r.chain.tested,r.chain.declines,r.chain.worst,r.chain.accepted]);
    same(chain.edges.map(q=>[q.i,q.j,q.a,q.b,q.pairs.map(t=>t.slice(1))]),r.chain.edges);
    function checkTrial(record,part) {
      for (const k of ['full','wait']) {
        const test = record[k], f = k==='full' ? sequence : record.selection.chosen;
        let passes=0;
        for (const [i,j,a,b,pairs] of test.edges) {
          same([f[i],f[j]],[a,b]);
          for (let c=0;c<dim;c++) {
            let plus=0,minus=0;
            for (let t=0;t<part[a].length;t++) {
              const delta=part[b][t][c]-part[a][t][c];
              plus+=Number(delta>0);
              minus+=Number(delta<0);
            }
            same([plus,minus],pairs[c]);
            const z=upper(plus,minus);
            if (20n*z.num<=z.den) passes++;
          }
        }
        same(passes,test.passes);
        same(test.edges.length+test.unchanged,12);
      }
    }
    // A strict intermediate choice has to cover the parent and be covered
    // by the full model. For each singleton assignment, the three pairs
    // can be counted independently.
    function countStrict(values) {
      const le=(a,b)=>values[a].every((x,k)=>x<=values[b][k]);
      if(!le(0,7)) return 0;
      let n=0;
      for (const f of sequence) {
        if (![1,2,4].every(b=>le(0,b&f)&&le(b&f,7))) continue;
        let ways=1;
        for (const [x,y] of [[1,2],[1,4],[2,4]]) {
          ways *= [0,x,y,x|y].filter(m=>le(x&f,m)&&le(y&f,m)&&le(m,7)).length;
        }
        n+=ways;
      }
      return n;
    }
    same(countStrict(v),r.including_start.feasible);
    for(let j=0;j<4;j++) {
      const a=ends[j], b=ends[j+1], trial=r.held[j];
      same(countStrict(counts(table.map(t=>t.slice(0,a).concat(t.slice(b))))),trial.selection.feasible);
      checkTrial(trial,table.map(t=>t.slice(a,b)));
    }
    ret.push([dim,original.count,chain.pass,chain.evidence,countStrict(v)]);
  }
  return ret;
}

console.log(JSON.stringify(verify(packed,saved,qualify,joint,upper)));
