"use strict";
const a=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto'),path=require('node:path');
const spawn=require('node:child_process').spawn;
const lines=require('node:readline');
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const fit=require('./abc_clipped.cjs').fit,guard=require('./redial_guard.cjs');
const modes=['linked','separate','raw','frozen'];
const pins={"abc_clipped.cjs":"7e9605c4fcceb18fbca8dd03edc527e5b045bb3ab719daf9ad62db9df128a0f1","redial_guard.cjs":"959791a8423a645de888341586dbc49c6299dab5e68879c4195db3b8a45d1f51","star_source.py":"e2409214b0a8dd4933f6a97d25d238395d041020fe8e41873150815f2aee9a25","budget_source.py":"a2d9a4ce3bf97e1ec462c9e3dd9109bb5b5814847da739de6fe73787523df85a","redial_source.py":"f6771acdf30987123ecfac9da8ed3e1cbc98783c54beeb009097fd1d021862f5"};
const pin='b48756681ec6f84e0af36979c5e9baa21ea8d9e7036b8764ea9b787bb0baf69b';
function train(raw){
  const x=JSON.parse(raw);
  a.equal(x.pin,pin);
  function build(data){
    a.equal(data.length,9);
    const result=fit(data.map(d=>d.full));
    return {forecasts:result.forecasts,n:result.state.reduce((s,x)=>s+x[0],0),clips:result.clipLog};
  }
  const main=build(x.train),extended=build(x.extended);
  a.ok(main.n<=65536&&extended.n>=main.n);
  return {pin,train:sha(raw),main,extended};
}
function strong(rows){
  return rows.every(([ll,br,cal,err])=>ll<0&&br<0&&cal<=0&&err<=0);
}
function diff(left,right){
  return left.map((r,i)=>r.map((x,j)=>Number((x-right[i][j]).toFixed(9))));
}
async function evaluate(fp,id,zip,py){
  const data=fs.readFileSync(fp);
  a.equal(sha(data),id);
  const p=JSON.parse(data);
  a.equal(p.pin,pin);
  const F=p.main.forecasts;
  const opt=Object.fromEntries(modes.map(k=>[k,guard.create(F.fixed8,k)]));
  for(const k of ['carry','adaptive','fixed24','fixed72'])opt[k]=guard.create(F[k],'frozen');
  opt.extended8=guard.create(p.extended.forecasts.fixed8,'frozen');
  let meta,open=false,n=0,count=0;
  const hashes=Object.fromEntries(Object.keys(opt).map(k=>[k,crypto.createHash('sha256')]));
  const job=spawn(py,['-IB',path.join(__dirname,'redial_source.py'),'stream',zip],{stdio:['ignore','pipe','inherit']});
  const exited=new Promise((resolve,reject)=>{job.once('error',reject);job.once('close',resolve)});
  const input=lines.createInterface({input:job.stdout,crlfDelay:Infinity});
  for await(const text of input){
    a.ok(!meta);
    const [kind,t,i]=JSON.parse(text);
    if(kind==='begin'){
      a.ok(!open);open=true;
      for(const v of Object.values(opt))v.begin();
    }else if(kind==='observe'){
      a.ok(open);n++;
      for(const [k,v] of Object.entries(opt)){
        const q=v.observe(t,i);
        hashes[k].update(JSON.stringify([t,i,...q])+'\n');
      }
    }else if(kind==='end'){
      a.ok(open);count++;
      for(const [k,v] of Object.entries(opt)){
        hashes[k].update('end\n');v.end(t);
      }
      open=false;
    }else{
      a.equal(kind,'meta');meta=t;
    }
  }
  a.equal(await exited,0);
  a.ok(meta&&!open&&count&&n);
  a.equal(meta.dialogs,count);
  a.equal(meta.pin,pin);
  const rows={};
  for(const [k,v] of Object.entries(opt)){
    const r=v.summary();
    a.equal(r.n,n);a.equal(r.dialogs,count);
    if(k!=='raw')a.ok(r.within);
    rows[k]={...r,predictions:hashes[k].digest('hex')};
  }
  for(const k of modes)a.deepEqual(rows[k].baseline,rows.frozen.scores);
  const delta=Object.fromEntries(['frozen','carry','adaptive','extended8'].map(k=>[k,diff(rows.linked.scores,rows[k].scores)]));
  const improves=rows.linked.moved>0&&strong(rows.linked.delta);
  const passed=improves&&strong(delta.carry)&&strong(delta.adaptive)&&!meta.overlap&&!meta.duplicate_ids&&!meta.duplicate_seq;
  return {train:id,meta,rows,delta,improves,passed};
}
async function main(){
  for(const [k,v] of Object.entries(pins))a.equal(sha(fs.readFileSync(path.join(__dirname,k))),v);
  const [cmd,...args]=process.argv.slice(2);
  if(cmd==='fit'&&args.length===1)console.log(JSON.stringify(train(fs.readFileSync(args[0]))));
  else if(cmd==='evaluate'&&args.length===4)console.log(JSON.stringify(await evaluate(...args)));
  else if(cmd==='selftest'){
    a.ok(strong([[-1,-1,0,0],[-1,-1,-1,-1]]));
    a.ok(!strong([[-1,-1,0,0],[0,-1,-1,-1]]));
    console.log(JSON.stringify(guard.selftest()));
  }else throw Error('fit train.json | evaluate fit.json sha256 zip python | selftest');
}
main().catch(e=>{console.error(e);process.exitCode=1});
