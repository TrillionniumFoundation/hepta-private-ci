'use strict';
const fs=require('node:fs'),path=require('node:path'),ok=require('node:assert/strict').ok;
const hash=s=>require('node:crypto').createHash('sha256').update(s).digest('hex');
function read(n,h){const s=fs.readFileSync(path.join(__dirname,n),'utf8');ok(hash(s)===h,n);return s}
function compare(left,right){
  const a=JSON.parse(left),b=JSON.parse(right),delta=[];
  function scan(x,y,path){
    if(Object.is(x,y))return;
    if(typeof x==='number'&&typeof y==='number'){
      const val=n=>{const v=new DataView(new ArrayBuffer(8));v.setFloat64(0,n);return v.getBigInt64(0)};
      const ulp=(x*y>=0)?Number(val(x)-val(y)):null;
      delta.push({path,v8:x,node:y,absolute:Math.abs(x-y),ulp});return;
    }
    ok(x&&y&&typeof x==='object'&&typeof y==='object'&&Object.keys(x).join('|')===Object.keys(y).join('|'));
    for(const k of Object.keys(x))scan(x[k],y[k],path+'/'+k);
  }
  scan(a,b,'');
  const maxAbs=Math.max(0,...delta.map(v=>v.absolute));
  const unchanged=k=>delta.every(z=>!z.path.includes(k));
  return {v8_bytes:left.length,node_bytes:right.length,changed:delta.length,maxAbs,
    primary_identical:unchanged('/results/theta/'),all_fields_identical:unchanged('/final/')&&unchanged('/frozen/'),
    all_address_counts_identical:unchanged('/addresses/'),correct_counts_identical:unchanged('/correct'),delta};
}

const result=read("rain_route_result.json","69e834e10377a94c878b5fdb08e17eb0b5ab34eb3e4c4f2f0f09346a85899786");
const node=read("rain_route_node.json","7eeae56935e13e1b49e31f196d4597c167e7cebdb8d37947a5873f666c8c2ea4");
const cpu=JSON.parse(read("rain_route_cpu.json","84f644c98fe88f1e4cf906457b2276e4a20d85a06c346a7cd9b452126203f20e"));
const out=compare(result,node),a=JSON.parse(result).results.theta.scores.mixture;
const keys=["/results/theta/scores/mixture/nll","/results/lag/scores/cold_mix/nll","/results/shift/scores/mixture/nll"];
ok(out.changed===3&&out.delta.every((v,i)=>v.path===keys[i]&&v.ulp===1));
ok(cpu.nll===a.nll&&cpu.brier===a.brier&&cpu.correct===a.correct);
ok(cpu.base_steps===1461&&cpu.edited_steps===729&&cpu.writes===730&&cpu.masks===729);
ok(cpu.old_output_peak<=1e-12);
console.log(JSON.stringify({...out,cpu_metrics_exact_match_v8:true},null,2));
