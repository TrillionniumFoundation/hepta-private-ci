'use strict';
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const p=require('./kroute_physical.json'),l=require('./kroute_local.json'),r=require('./kroute_android.json'),d=r.reply;
const entries=[p.old,p.new,p.old],src=require('./star_isolated.json').manifest;
const host=require('./regional_hosts.json'),delay=require('./regional_delay.json');
a.equal(r.exit,0);
a.equal(p.new.pin,src.pin);a.deepEqual(p.new,p.undo);
a.deepEqual([p.protected,p.decoder.reads,p.receiver.repairs,p.edits,p.slots],[1017*997,3051,26,15,345]);
a.equal(d.packet,p.sha256);a.equal(l.packet,crypto.createHash('sha256').update(JSON.stringify(['v','old','patch','queries','lex'].map(k=>require('./kroute_packet.json')[k]))).digest('hex'));
a.equal(d.history[1].plan,host.android.reply.plan);a.equal(d.history[1].body,delay.body);
a.equal(d.history[1].plan,host.desktop.reply.plan);
a.deepEqual(d.history[1].counts,delay.request.map(x=>(x[2]-100)/10));
a.deepEqual([d.reopens,d.refusals,d.app_launches,d.removed,d.sdk,d.abi],[6,3,0,true,37,'x86_64']);
for(const [i,v] of d.history.entries()){
 const z=l.history[i];
 a.equal(v.weight,l.weights[i]);a.equal(v.weight,entries[i].weights);
 for(const k of ['counts','body','plan','rows'])a.deepEqual(v[k],z[k]);
 a.equal(v.rows,[23,26,23][i]);a.equal(v.total,600+10*v.rows);
}
a.deepEqual(d.history[0],d.history[2]);
const path=process.argv[2]||__dirname+'/kroute_packet.json';
a.equal(crypto.createHash('sha256').update(fs.readFileSync(path)).digest('hex'),p.sha256);
const verify=JSON.parse(require('node:child_process').execFileSync(process.execPath,[__dirname+'/kroute_check.cjs',path,__dirname+'/kroute_local.json']));
a(verify.verified);a.equal(verify.negative,8);
console.log(JSON.stringify({records:verify.rows,totals:d.history.map(x=>x.total),sqlite:d.sqlite,plan:verify.plan}));
