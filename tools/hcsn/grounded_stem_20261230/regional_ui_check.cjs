'use strict';
const fs=require('node:fs'),a=require('node:assert/strict'),crypto=require('node:crypto');
const raw=n=>fs.readFileSync(__dirname+'/'+n);
const hash=v=>crypto.createHash('sha256').update(v).digest('hex');
const app=require('./regional_ui.json'),check=require('./regional_ui_verify.json');
const hosts=require('./regional_hosts.json'),plan=raw('regional_request.json');
const request=JSON.parse(plan);
a.deepEqual(request,hosts.desktop.reply.request);
for(const host of Object.values(hosts))a.equal(host.reply.plan,hash(plan));
a.equal(app.input,hash(plan));a.equal(check.input,app.input);
a(app.ok&&app.removed&&check.verified);a.equal(app.saved,6);a.equal(app.restored,6);
a.equal(check.controls.length,10);
a.equal(hash(raw('regional_ui.json')),'02959d91c41e19fd5608c883138cda70a1da0101abdeb90cf1d0fd02edee643a');
const steps=app.cases.map((v,i)=>{
    const [name,start,goal]=request[i];
    a.equal(v.region,name);
    for(const [s,n] of [['open',start],['typed',goal],['loaded',goal],['final',start]]){
       a.equal(v[s][v.slot].label,name);a.equal(v[s][v.slot].stock,n);
    }
    a.equal(v.initial,v.before_save);a.equal(v.restart,v.saved);
    a.notEqual(v.saved,v.initial);a.equal(v.undo,v.restored);a.equal(v.restored,v.initial);
    return v.slot;
});
a.equal(new Set(steps).size,6);
console.log(JSON.stringify({steps,saves:check.saves,undos:check.undos,controls:check.controls.length}));
