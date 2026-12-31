'use strict';
// Only the decoded 0.1B readout is used for inference. No gold input to either adapter.
const fs=require('node:fs'),assert=require('node:assert/strict'),h=require('node:crypto');
const K=require('./knowledge_bank.cjs'),facts=fs.readFileSync(__dirname+'/knowledge_facts.txt','utf8');
const field=new Int8Array(fs.readFileSync(process.argv[2]));
assert.equal(h.createHash('sha256').update(field).digest('hex'),require('./joint_physical.json').read);
const model=K.system(facts,field);
const ask=(q,type)=>{
  const {full}=model.predict(q),entry=model.lex[full];
  return entry?.type===type?entry.code:null;
};
const queries=['Ottawa','Tokyo','Cairo','Lisbon','Pretoria','Berlin','Canberra','Nairobi','Warsaw','Beijing','Lima','Brasilia','Oslo','Buenos Aires','Bangkok','Seoul','Vienna','Rome','Stockholm','Madrid','Kathmandu','Wellington','Dublin','Paris'];
const rows=[],rejected=[];
for(const city of queries){
  const country=ask('Which country has its capital in '+city+'?','country');
  const region=ask('What is the continent of '+city+'?','region');
  const money=ask('What is the currency in '+city+'?','money');
  if(!country||!region||!money){rejected.push(city);continue}
  assert(/^[A-Z]{2}$/.test(country)&&/^[A-Z]{2}$/.test(region)&&/^[A-Z]{3}$/.test(money));
  rows.push([city,country,region,money]);
}
for(const city of ['Zyqlopolis','Tokyo or Osaka and Paris','former capital of Sweden','the fictional London']){
  assert.equal(ask('What is the currency in '+city+'?','money'),null);
}
assert.equal(new Set(rows.map(a=>a[1])).size,rows.length);
console.log(JSON.stringify({queries:queries.length,rejected,rows,notices:4,source:require('./joint_physical.json').full}));
