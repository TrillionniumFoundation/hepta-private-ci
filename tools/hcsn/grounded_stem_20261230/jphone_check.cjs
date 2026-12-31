// Reference unpacking. No SQL, Android caller or Python imports.
"use strict";
function reference(d,hash){
  function need(x){if(!x)throw Error("reference")}
  const read=name=>JSON.parse(d[name]),toJSON=JSON.stringify;
  const digest=x=>hash(toJSON(x));
  const app=read("japp_cpu.json"), packet=read("kroute_packet.json"), prior=read("kroute_android.json").reply;
  const plan=read("pcast_cpu.json").clean.rows;
  need(hash(d["japp_cpu.json"])==="8b989a61202516b81c52ed4903d60e45d1b14cc6fcf23eb2a78e40a50aeaadeb");
  need(hash(d["kroute_packet.json"])===prior.packet&&digest(plan)===app.plan);
  const book=app.workbook.archive_sha256;
  function decode(s){
    let b=[],acc=0,n=0;
    for(const ch of s){
      const k="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".indexOf(ch);
      need(k>=0); acc=acc*64+k; n+=6;
      if(n>=8){n-=8;b.push(acc>>n);acc&=(1<<n)-1}
    }
    need(!n); return b;
  }
  const old=decode(packet.old),patch=decode(packet.patch),changed=old.slice();
  need(old.length===1017*12&&patch.length===42);
  for(let k=0;k<42;k+=14){
    const id=patch[k]+256*patch[k+1];need(id===2+k/14);
    changed.splice((id-1)*12,12,...patch.slice(k+2,k+14));
  }
  const names=new Map(packet.lex.map(([id,type,text])=>[id,[type,text]]));
  function resolve(id,type){
    const [kind,name]=names.get(id);need(type===kind);return name;
  }
  function state(stage){
    let src=stage===1?changed:old;
    let floats=new ArrayBuffer(1017*27*4),out=new DataView(floats),words=[null];
    for(let i=0;i<1017;i++){
      let n=0n;
      for(let k=11;k>=0;k--)n=n*256n+BigInt(src[i*12+k]);
      let symbols=[];
      for(let k=0;k<27;k++){
        const v=Number(n%11n);n/=11n;
        symbols.push(v);out.setFloat32((i*27+k)*4,v,true);
      }
      const w=Array.from({length:8},(_,p)=>symbols[3*p]+11*symbols[3*p+1]+121*symbols[3*p+2]);
      need(!n&&w[0]===i+1);words.push(w);
    }
    const weight=hash(Array.from(new Uint8Array(floats)));
    let bins={},body="",cities=0;
    for(let [id,city] of packet.queries){
      const country=words[id][2];
      if(country===0)continue;
      const zone=resolve(words[country][3],"region");
      const currency=resolve(words[country][4],"money");
      body+=[city,resolve(country,"country"),zone,currency].join(",")+"\n";
      bins[zone]=(bins[zone]||0)+1;cities++;
    }
    const ref=prior.history[stage];
    need(weight===ref.weight&&hash(body)===ref.body&&cities===ref.rows);
    const regions=Object.keys(bins).sort(),counts=regions.map(k=>bins[k]);
    const rows=regions.map(k=>{
      let delta=stage===1?10*bins[k]:0;
      return [k,100,100+delta,delta];
    });
    const state=digest(rows);need(state===app.digest_states[stage]);
    return {stage,weight,cities,counts,rows,book:book[stage],state,
            entries:Array.from({length:stage+1},(_,i)=>i),terminal_repaired:false};
  }
  const timeline=[0,1,2].map(state),repair={...timeline[2],entries:[0,2],terminal_repaired:true};
  const source=hash(d["japp_cpu.json"]), binding=digest([source,app.plan,book,app.digest_states,prior.packet]);
  const wrong=timeline[1].rows.map(r=>r.slice());
  for(let i of [2,3]){wrong[i][2]=310-wrong[i][2];wrong[i][3]=wrong[i][2]-100}
  need(wrong.reduce((s,row)=>s+row[2],0)===860&&digest(wrong)!==timeline[1].state);
  return {schema:"jphone.v1",app:source,binding,packet:prior.packet,plan:app.plan,timeline,repair};
}
function verify(ref,actual){
  const canonical=v=>JSON.stringify(v,(_,x)=>x&&typeof x==="object"&&!Array.isArray(x)?
    Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x);
  for(let k of Object.keys(ref))if(canonical(ref[k])!==canonical(actual[k]))throw Error(k);
  const live=actual.target.mode==="android-test";
  if(live?(actual.target.sdk!==37||actual.target.abi!=="x86_64"||actual.target.app_launches!==0||
       actual.target.sqlite!=="3.50.6"):actual.target.mode!=="offline")throw Error("platform");
  if(actual.removed!==true||actual.external_authority!==false||actual.device_replayed_after_terminal!==false||
     actual.paired_rollback_reaccepted!==false||actual.simultaneous_rollback_reaccepted!==(live?null:true)||
     actual.reopens!==(live?8:9)||actual.witness_processes!==(live?12:13)||
     actual.stale_sql_rejections!==2||actual.same_total_wrong_rows!=="rejected")throw Error("case");
  return {checked:true,mode:actual.target.mode,binding:ref.binding};
}
if(typeof module!=="undefined"&&require.main===module){
  const fs=require("node:fs"),crypto=require("node:crypto");
  const hash=x=>crypto.createHash("sha256").update(typeof x==="string"?x:Buffer.from(x)).digest("hex");
  const ref=reference(JSON.parse(fs.readFileSync(0,"utf8")),hash);
  const result=process.argv[2]?verify(ref,JSON.parse(fs.readFileSync(process.argv[2],"utf8"))):ref;
  console.log(JSON.stringify(result,null,2));
}
