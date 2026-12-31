'use strict';
// Trust boundary. This pass extracts text only. No labels leave this process.
const {sha,pin,norm}=require('./gsm_edit.cjs');
const {check}=require('./gsm_front.cjs');
const origin={repo:'google-research-datasets/MGSM-Rev2',ref:'5f091edeae66ebc605ac4f98dca07a6c345f0060'};
const flat=v=>JSON.stringify(v)+'\n';
function lines(raw){
  return raw.replace(/^\uFEFF/,'').replace(/\r?\n$/,'').split(/\r?\n/);
}
function questions(raw){
  const rows=lines(raw);
  check(rows.length===250,'row count');
  return rows.map(line=>{
    const p=line.indexOf('\t');check(p>0,'missing tab');
    const t=line.slice(0,p);check(t.trim(),'missing text');return t;
  });
}
function strip(raw){
  const out={},source={};
  for(const l of ['en','zh']){
    out[l]=questions(raw[l]);
    source[l]={file:'MGSM-Rev2/mgsm_'+l+'.tsv',bytes:Buffer.byteLength(raw[l]),sha256:sha(raw[l])};
  }
  return {out,source};
}
function audit(train,q){
  check(sha(train)===pin,'train pin');
  const canon=t=>norm(t).replace(/\d+(?:[.,]\d+)*/g,'#');
  const seen=train.trimEnd().split('\n').map(r=>JSON.parse(r).question);
  const exact=new Set(seen.map(norm)),mask=new Set(seen.map(canon));
  const overlap=q.en.filter(t=>exact.has(norm(t))).length;
  const masked=q.en.filter(t=>mask.has(canon(t))).length;
  return {overlap,masked,unique:['en','zh'].map(l=>new Set(q[l].map(norm)).size)};
}
function seal(train,q,source,raw){
  const t=JSON.parse(raw),d=sha(JSON.stringify(q));
  check(t.input===d&&raw===flat(t),'binding');
  return {origin,source,train:pin,audit:audit(train,q),N:250,questions:sha(flat(q)),fit:t.fit,
    trial:{bytes:Buffer.byteLength(raw),sha256:sha(raw)}};
}
module.exports={lines,strip,seal,flat};
if(require.main===module){
  const fs=require('node:fs'),read=p=>fs.readFileSync(p,'utf8');
  const [mode,a,b,c,d]=process.argv.slice(2);
  if(mode==='strip'){
    const t=strip({en:read(a),zh:read(b)});
    fs.writeFileSync(c,flat(t.out),{flag:'wx',mode:0o600});
    fs.writeFileSync(d,flat(t.source),{flag:'wx',mode:0o600});
  }else if(mode==='seal'){
    process.stdout.write(flat(seal(read(a),JSON.parse(read(b)),JSON.parse(read(c)),read(d))));
  }else throw Error('expected strip or seal');
}
