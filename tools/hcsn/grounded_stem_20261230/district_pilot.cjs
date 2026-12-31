'use strict';
// Synthesized draft task. Input is the joint knowledge readback, never real bookings.
const B=require('./pilot_receipt.cjs'),fs=require('node:fs'),assert=require('node:assert/strict');
const c=JSON.parse(fs.readFileSync(0,'utf8'));
assert.equal(c.source,require('./joint_physical.json').full);
assert.equal(c.rows.length,23);
const two=x=>String(x).padStart(2,'0');
const records=[];
for(const [i,[city,country,region,currency]] of c.rows.entries()){
    const hotel=i%2===1;
    const draft={tx:'D'+String(101+37*i).padStart(3,'0'),session:3200+i,epoch:4,scope:'draft_only',
        domain:hotel?'hotel':'restaurant',venue:city+' '+currency,
        date:two(1+i%12)+'-'+two(1+(9*i)%28),
        time:hotel?null:two((12+i)%24)+':'+two((13*i)%60),people:1+(19*i)%31,
        rooms:hotel?1+i%5:null,nights:hotel?1+i%11:null};
    const sender=B.endpoint(draft,true,"sender"),receiver=B.endpoint(draft,true,"receiver");
    const x=sender.begin(),obs=B.receive(x,'full');
    assert.ok(obs&&obs.phase===1&&B.same(obs.draft,draft));
    const back=receiver.answer(x);
    assert.ok(back&&sender.finish(back)&&!sender.finish(back));
    const alt={...draft,venue:'Central '+country};
    const packet=B.emit(alt),peer=B.endpoint(draft,true,"receiver");
    assert.equal(B.projection(alt),B.projection(draft));
    assert.equal(peer.answer(packet),null);
    const damaged=x.slice();damaged.fill(0,2*B.P+4*B.S,2*B.P+5*B.S);
    assert.equal(B.receive(damaged),null);
    records.push({draft,word:obs.word,samples:x.length+back.length});
}
console.log(JSON.stringify(records));
