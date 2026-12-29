/** Independent Node-only encoder and comparison for the published TCV1 fixture.
 *  node verify457.mjs                 portable, with sibling work449 and work450
 *  node verify457.mjs --physical      also read the four files and original vectors
 *  No source imports, process launching, writes, credentials or network actions.
 */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {inflateSync} from 'node:zlib';

const args = process.argv.slice(2);
const physical = args.at(0) === '--physical';
assert.deepEqual(args, physical ? ['--physical'] : []);
const file = path => readFileSync(new URL(path, import.meta.url));
const digest = (algo,...parts) => {
  const h=createHash(algo);
  for (const part of parts) h.update(part);
  return h.digest();
};
const hex = x => x.toString('hex');
const sha = (...parts) => digest('sha256',...parts);
const check = (p,id) => {
  const b=file(p);
  assert.equal(hex(sha(b)), id, p);
  return b;
};
const projection=JSON.parse(check('projection457.json','763b7abeabc7b8f5b87fa558c44fefee76eaef36427b610ddb82653ddfbe2995'));
const checksums=(p,id)=>Object.fromEntries(check(p,id).toString().trim().split('\n').map(line=>{
  const [sum,name]=line.split('  ');
  assert.match(sum,/^[a-f0-9]{64}$/);
  return [name,sum];
}));
const transfer=checksums('../work449/TRANSFER.sha256','bfbeb25e801cfea83b63857d737a102b81f0346c1c5e831a222b57ef15be8ad2');
const prior=JSON.parse(check('../work449/vector449.json',transfer['vector449.json']));
const field=checksums('../work450/SHA256SUMS','d5dae2f6ea73d269f776e7588dd99572f494de6a69d4a9c7835d232edd38b661');
const reference=inflateSync(Buffer.from(prior.wire_zlib_b64,'base64'));
assert.equal(reference.length,2413);

class Encoder {
  constructor(magic='') { this.segments=[Buffer.from(magic,'ascii')]; }
  bytes(...parts) { this.segments.push(...parts); return this; }
  integer(n,len) {
    const b=Buffer.alloc(len);
    if(len===8) b.writeBigUInt64BE(BigInt(n));
    else b.writeUIntBE(n,0,len);
    return this.bytes(b);
  }
  framed(data,len=4) { return this.integer(data.length,len).bytes(data); }
  indexes(a) {
    this.integer(a.length,2);
    for (const index of a) this.integer(index,2);
    return this;
  }
  result() { return Buffer.concat(this.segments); }
}
const id=(tag,wire)=>sha('trnm.cell-'+tag+'.v1\0',wire);
const context=runtime=>{
  const v=new Encoder().framed(Buffer.from('complete-version-test','ascii'),1);
  for (let n=1;n<=4;n++) v.bytes(Buffer.alloc(32,n));
  return v.bytes(runtime).result();
};
const ordered=createHash('sha256');
const members=[];
function member(ctx,path,physicalName,seed,kind,deps) {
  const expected=Buffer.alloc(32769);
  for(let i=0;i<expected.length;i++) expected[i]=(seed+i%251)&255;
  const data=physical ? check('../work449/'+physicalName,transfer[physicalName]) : expected;
  assert.ok(data.equals(expected));
  const payload=sha(data);
  assert.equal(hex(payload),transfer[physicalName]);
  ordered.update(data);
  const width=16384;
  const m=new Encoder('TCM1').bytes(ctx).integer(data.length,8).bytes(payload)
    .integer(width,4).integer(Math.ceil(data.length/width),4);
  const chunks=[];
  for(let start=0;start<data.length;start+=width) {
    const piece=data.subarray(start,Math.min(data.length,start+width));
    const h=sha(piece);
    m.integer(piece.length,4).bytes(h);
    chunks.push(hex(h));
  }
  const manifest=m.result(), key=id('manifest',manifest);
  const description=new Encoder().framed(Buffer.from(path,'ascii'),2).integer(kind,1)
    .bytes(key,payload).integer(data.length,8).indexes(deps).result();
  const record={name:path,manifest:hex(key),payload:hex(payload),bytes:data.length,chunks};
  const item={manifest,key,description,record};
  members.push(item);
  return item;
}
function closure(ctx,generation,profile,index,objects) {
  const release=new Encoder('TCR1').bytes(ctx).integer(objects.length,4);
  for(const key of objects.map(o=>o.key).sort(Buffer.compare)) release.bytes(key);
  return new Encoder('TCD1').integer(generation,8).bytes(Buffer.alloc(32,profile))
    .framed(release.result()).indexes([index]).integer(objects.length,2)
    .bytes(...objects.map(o=>o.description)).result();
}
const environment=context(Buffer.alloc(32,5));
const env=closure(environment,1,6,1,[
  member(environment,'libraries.bin','libraries.bin',11,6,[]),
  member(environment,'runtime.bin','runtime.bin',12,6,[0])
]);
const envId=id('dependency-closure',env);
const network=context(envId);
const graph=closure(network,2,7,0,[
  member(network,'base.bin','base.bin',21,1,[1]),
  member(network,'tokenizer.json','tokenizer.bin',22,2,[])
]);
const roster=id('model-router-roster',Buffer.alloc(2));
const modelOf=graph=>new Encoder('TMR1').framed(graph).bytes(roster).integer(0,1).result();
const model=modelOf(graph);
function envelope(input) {
  const stream=new Encoder('TCV1').framed(model).framed(env).integer(input.length,2);
  const sorted=input.slice().sort((a,b)=>Buffer.compare(a.key,b.key));
  for(const part of sorted) stream.framed(part.manifest);
  return {wire:stream.result(),segments:stream.segments,byId:sorted};
}
function* orderings(set) {
  if (!set.length) {yield [];return;}
  for(const chosen of set)
    for(const tail of orderings(set.filter(x=>x!==chosen))) yield [chosen,...tail];
}
const {wire,segments,byId}=envelope(members);
let orders=0;
for(const incoming of orderings(members)) {
  assert.ok(envelope(incoming).wire.equals(reference));
  orders++;
}
assert.equal(orders,24);
assert.equal(wire.length,prior.wire_bytes);
assert.ok(wire.equals(reference),'exact TCV1 bytes');
const wireDigest=sha(wire);
const commitment=digest('sha512','TRNM/Cell/CompleteVersion/v1\0',wire);
assert.ok(sha(...segments).equals(wireDigest));
assert.ok(digest('sha512','TRNM/Cell/CompleteVersion/v1\0',...segments).equals(commitment));
const version={
  wire_sha256:hex(wireDigest),
  model_root:hex(id('model-release-root',model)),
  environment_closure:hex(envId),
  commitment_sha512:hex(commitment),
  derived_empty_roster_environment_root:hex(id('model-release-root',modelOf(env)))
};
for(const field of ['wire_sha256','model_root','environment_closure','commitment_sha512'])
  assert.equal(version[field],prior[field]);
const files=members.map(m=>m.record);
const replica={version,files,ordered_payload_sha256:ordered.digest('hex'),
  payload_B:files.reduce((n,r)=>n+r.bytes,0),chunk_checks:files.reduce((n,r)=>n+r.chunks.length,0)};
assert.equal(replica.payload_B,prior.payload_bytes);
assert.equal(replica.chunk_checks,prior.chunk_scans);
const slots=[];
for(let slot=1;slot<=3;slot++) {
  // These local publication pointers pre-exist in work449 and are not TCV1 fields.
  const pointer=new Encoder('R449').integer(slot,2).bytes(wireDigest,commitment).result();
  const python=[];
  for(const mode of ['install','read']) {
    const name=mode+'-'+slot+'.json';
    const r=JSON.parse(check('../work450/'+name,field[name]));
    assert.deepEqual([r.slot,r.mode,r.source_vector_pin,r.agent_sha256],
      [slot,mode,transfer['vector449.json'],transfer['replica449.py']]);
    assert.deepEqual([r.version_B,r.pointer_B,r.pointer_sha256,r.production_observation],
      [wire.length,pointer.length,hex(sha(pointer)),false]);
    assert.deepEqual([r.payload_B_per_scan,r.chunks_per_scan,r.replica_scans,r.source_scans],
      [replica.payload_B,replica.chunk_checks,1,Number(mode==='install')]);
    assert.deepEqual(r.replica,replica);
    python.push(r.python);
  }
  slots.push({slot,python,pointer_sha256:hex(sha(pointer))});
}

function compareSources() {
  const source='../src441/formal/pon-nakamoto-v1/vectors/';
  const v=JSON.parse(check(source+'cell-complete-version-v1.json','12be018a805506efc4f8dc9ba47186f7c95a67565e29d1f611429d6b199e0bc1'));
  assert.equal(v.wire_hex,hex(wire));
  for(const key of ['commitment_sha512','wire_bytes','model_root','environment_closure','payload_bytes','chunk_scans'])
    assert.equal(v[key],prior[key]);
  // Separate ledger format. Only existing public artifact and update IDs are recomputed.
  const le=(n,len)=>{const b=Buffer.alloc(len);b.writeUIntLE(n,0,len);return b;};
  const pon=(label,...parts)=>{
    const domain=Buffer.from(label,'ascii');
    return sha('TRNM-PON1\0',le(domain.length,2),domain,...parts.flatMap(p=>[le(p.length,4),p]));
  };
  const ledger=JSON.parse(check('../src441/config/pon/ledger-v1.json','6755e36aab0ab9f4743da331a8dcd3374d657ff80f027ecf28db922e6d5ea39a'));
  assert.equal(ledger.schema,projection.spec.ledger_schema);
  const ext=JSON.parse(check(source+'model-evolution-v5.json','c572fea49b7ea4c1beee64623c499fe2565ab462bfe431747aeaea0dc27db1e5'));
  const bytes=h=>Buffer.from(h,'hex');
  const rows=[];
  for(const name of ['first','second','neutral']) {
    const sample=ext[name], payload=bytes(sample.payload), full=bytes(sample.model);
    assert.equal(payload.subarray(0,4).toString(),'ILF3');
    assert.equal(full.subarray(0,4).toString(),'ILM3');
    const fieldAt=k=>payload.subarray(10+32*k,42+32*k);
    assert.equal(hex(fieldAt(0)),ext.context.family);
    assert.equal(hex(full.subarray(6,38)),ext.context.family);
    const artifact=pon('integer-linear-model-artifact-v3',full);
    assert.equal(hex(artifact),sample.artifact);
    assert.ok(artifact.equals(fieldAt(3)));
    const round=payload.subarray(234,242);
    assert.equal(round.readBigUInt64LE(),BigInt(rows.length));
    const update=pon('integer-linear-model-update-v3',bytes(ext.context.network),bytes(ext.context.parameters),
                     fieldAt(0),fieldAt(1),fieldAt(2),round,full);
    assert.equal(hex(update), sample.update);
    assert.ok(update.equals(fieldAt(4)));
    rows.push({name,artifact_id_equal:true,update_id_equal:true,full_bytes:full.length});
  }
  return {checked_physical_files:members.length,original_tcv1_bytes:wire.length,ledger:rows};
}

function coverage(p) {
  const pub=p.spec.publisher;
  assert.deepEqual([pub.magic,pub.version,pub.algorithm_tag,pub.algorithm],['CPV3',3,'0x65','ML-DSA-65']);
  assert.equal(pub.field_bytes.reduce((n,x)=>n+x),pub.statement_bytes);
  assert.equal(pub.statement_bytes+pub.signature_bytes,3509);
  assert.ok(Object.values(p.flags).every(v=>v===false));
  const labels=new Set(),groups=[];
  for(const g of p.ci_modules) {
    assert.deepEqual([g.status,g.component_execution_passed,g.production_activation],['HOLD',true,false]);
    const counts=[];
    for(const c of g.commands) {
      assert.equal(c.exit,0);
      assert.equal(c.release,false);
      assert.equal(c.passed,c.label_sha256.length);
      for(const name of c.label_sha256) {
        assert.match(name,/^[0-9a-f]{64}$/);
        labels.add([c.package,c.target,name].join('/'));
      }
      counts.push(c.passed);
    }
    groups.push({owner:g.name,recorded_passes:counts,status:g.status});
  }
  const total=groups.flatMap(g=>g.recorded_passes).reduce((n,b)=>n+b);
  assert.equal(total,133);
  assert.equal(labels.size,133);
  for(const b of p.builds)
    assert.deepEqual([b.exit,b.package,b.test,b.release,b.compiled_only],
      [0,'trnm-pon-node','public_v3_from_zero',true,true]);
  const count=new Set(p.builds.map(b=>b.binary_sha256)).size;
  assert.equal(count,2);
  const past=p.prior_positive;
  assert.equal(past.original_rust_tests,past.ed25519_rfc8032+past.tuf_tap21);
  assert.deepEqual([past.wycheproof_valid_65,past.chain_empty_context_65],[79,77]);
  return {commit:p.commit,cpv3_declared_bytes:pub.statement_bytes+pub.signature_bytes,
    signature_operations_here:0,groups,distinct_archived_target_case_ids:labels.size,
    distinct_release_test_binaries:count,release_test:p.builds[0].test,release_ready:p.flags.release_ready};
}
const result={mode:physical?'four-public-files':'regenerated-public-bytes',
  assembly:{tcv1_bytes:wire.length,model_tmr1_bytes:model.length,model_tcd1_bytes:graph.length,
    environment_tcd1_bytes:env.length,manifest_bytes:byId.map(m=>m.manifest.length),
    arrival_orders:orders,ordered_segments:segments.length,manifest_order:byId.map(m=>m.record.name),chunk_checks:replica.chunk_checks,
    payload_bytes:replica.payload_B,ordered_payload_sha256:replica.ordered_payload_sha256,version},
  matched_existing_receipts:slots.length*2,slots,metadata:coverage(projection)};
if(physical) result.source_checks=compareSources();
console.log(JSON.stringify(result,null,2));
