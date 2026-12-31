'use strict';
// Emit typed fields, test addresses, and inverse lexical codes. Do not store any question-to-answer cache.
const fs=require('node:fs'),a=require('node:assert/strict'),crypto=require('node:crypto');
const K=require('./knowledge_bank.cjs'),T=require('./knowledge_typed.cjs');
const read=k=>fs.readFileSync(__dirname+'/'+k,'utf8');
const env=T.extend(K,read('knowledge_facts.txt'),read('knowledge_typed.txt'));
const names=['Pretoria','Cape Town','Bloemfontein'],lex=env.lex.slice();
const free=lex.map((x,i)=>!x&&!env.fresh[i]&&i?i:0).filter(Boolean);
const owner=lex.findIndex(x=>x?.type==='country'&&x.code==='ZA');
a.equal(K.decode(env.out,owner,0),0);
const edits=names.map((v,i)=>{
    const j=free[i];
    a(!lex.some(l=>l?.aliases.includes(v)));
    lex[j]={type:'city',aliases:[v],code:''};
    return [j,1,0,owner];
});
const {out,inverse}=K.edit(env.out,edits);
a.deepEqual(K.edit(out,inverse).out,env.out);
const cities=['Ottawa','Tokyo','Cairo','Lisbon','Pretoria','Berlin','Canberra','Nairobi','Warsaw','Beijing','Lima','Brasilia','Oslo','Buenos Aires','Bangkok','Seoul','Vienna','Rome','Stockholm','Madrid','Kathmandu','Wellington','Dublin','Paris',...names.slice(1)];
const parse=K.reader(lex);
const ids=cities.map(v=>{
    const [i,path]=parse('Which country has its capital in '+v+'?');
    a.equal(lex[i].type,'city');a.deepEqual(path,[1]);
    a.deepEqual(parse('What is the continent of '+v+'?'),[i,[1,2]]);
    a.deepEqual(parse('What is the currency in '+v+'?'),[i,[1,3]]);
    return i;
});
a.equal(new Set(ids).size,cities.length);
for(const [i,v] of env.lex.entries())if(v)for(let r=0;r<7;r++){
    a.equal(K.traverse(env.lex,env.table,i,[r]),K.traverse(lex,out,i,[r]));
}
a.equal(K.traverse(lex,out,...parse('What is the capital of South Africa?')),0);
const hash=x=>crypto.createHash('sha256').update(x).digest('hex');
const reverse=Object.fromEntries(lex.map((x,i)=>x&&x.code?[i,[x.type,x.code]]:null).filter(Boolean));
const data={typed:hash(env.out),out:hash(out),edits,reverse,cities,ids};
if(require.main===module)console.log(JSON.stringify(data));
module.exports={data,lex,out};
