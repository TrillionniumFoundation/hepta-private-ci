'use strict';
const a=require('node:assert/strict'),K=require('./knowledge_bank.cjs');
const {data,lex,out}=require('./meta_routes.cjs');
const report=require('./meta_routes.json'),r=require('./meta_routes_hosts.json');
const fs=require('node:fs'),digest=v=>require('node:crypto').createHash('sha256').update(v).digest('hex');
a.equal(report.parent,require('./meta_ready.json').valid);
a.equal(report.old_count,23);a.equal(report.new_count,26);
a.equal(report.changed,15);a.equal(report.outside,0);a(report.undo);
a.equal(report.old_digest,require('./district_pc.json').body);
a.equal(report.control.good,1017);a.equal(report.control.rejected,79);
a.equal(report.wire.good-report.control.good,1043);
a.equal(report.wire.rejected-report.control.rejected,1043);
a.equal(report.wire.program,report.control.program);
a.equal(report.read.reads,1118);a.equal(report.read.reject,1);
const rows=data.ids.map((i,j)=>[data.cities[j],...[ [1],[1,2],[1,3] ].map(p=>lex[K.traverse(lex,out,i,p)].code)]);
const render=v=>v.map(row=>row.join(',')+'\n').join('');
a.equal(digest(render(rows)),report.new_digest);
a.equal(new Set(rows.map(r=>r[1])).size,24);
a(rows.filter(v=>v[1]==='ZA').every(v=>v[2]==='AF'&&v[3]==='ZAR'));
if(process.argv[2]){
    const items=JSON.parse(fs.readFileSync(process.argv[2]));
    a.deepEqual(items.rows,rows);a.equal(items.source,report.full);
}
for(const e of Object.values(r)){
    a.equal(e.exit,0);
    a.equal(e.reply.source,report.full);a(e.reply.removed);
    a.equal(e.reply.rows,26);
    const txt=JSON.stringify(e.reply).replaceAll('":','": ').replaceAll(',',', ')+'\r\n';
    a.equal(digest(txt),e.chunk);
}
const d=r.desktop.reply,u=r.android.reply;
a.equal(d.body,report.new_digest);a.equal(d.fields,104);a(d.pdf_ok&&d.reopen);
a.equal(u.app_launches,0);a.equal(u.input_sha256,d.body);
const cmp=(x,y)=>Number(x>y)-Number(x<y);
a.equal(digest(render(rows.slice().sort((a,b)=>cmp(a[2],b[2])||cmp(a[0],b[0])))),u.sorted_sha256);
const totals={};
for(const x of rows)totals[x[2]]=(totals[x[2]]||0)+1;
a.deepEqual(totals,u.observed);
console.log(JSON.stringify({source:d.source,fields:d.fields,totals,undo:report.undo}));
