// Standalone frozen-receipt consumer. No imports from producer code and no dynamic paths.
"use strict";
const SNAPSHOT="df90f76a7251038153a29f1edb266bf1bba5084c", PINS={
  "kroute_packet": "947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f",
  "kroute_physical": "300e926c5edda3b9ffd3cc43ec0e568b8690cb2faa1ff94fdce2c1e6a1a19b7c",
  "kroute_hia_full": "b7f9e0dce84699c7c11e89b44f096bbeba30880535b5b9179a9d5ee0ccbb169d",
  "kroute_android": "ee98e9300a6d7449797dff1e87bec04f22e078c7e3dadcc9746381a6c0f038bd",
  "regional_hosts": "a3735922ea848c571d03288cd015ae0376e355ade140b5d447c504e69e4ae5c1",
  "pcast_cpu": "e4bf8fac1ccdbc49cb689e34fe70fb0237a04d388adbb5c2ba3505b6a6b6b386",
  "japp_cpu": "8b989a61202516b81c52ed4903d60e45d1b14cc6fcf23eb2a78e40a50aeaadeb",
  "jphone_offline": "6cbd7c6fa44622ca8c9c7bcb7a396946abeb792209886065d8ebac37e0195e63",
  "jphone_android": "96cca919e9674afa922f02389a9b0d8b0816f7eb58ac1d0cba7a93444b01f960",
  "redial_fit": "eda982f3279a37e07a4b66085d65158cc9fae4eaa73e2b20bf26f77004ebff32",
  "redial_result": "7e1576c1c6944eb8aa11a37d63276fad152f6e4b95609b7b1f269367869367af",
  "redial_physical": "3a9d515d49615b77a0f75b63c44643ff0947f0233278749881f278ae85309cc4",
  "redial_bank_hia": "83d4c1968f0fa6e7186a92d92d490033ab19d937b1d7deaa8f7330a3454d509b",
  "redial_link_live": "4918f2bb31d7467f7095c4e3151830ef82e780e45aa943b9e8860a265b935757",
  "redial_persistent": "7bd93325c07fc0b2f4d39f72c75a6cfea6e5c2cd7304ed58f6f38f2432bf6cbd",
  "redial_material": "d3bf6299e24de58af68b7cff201309e96a3bc47f1273beffcc5c325e0b7eaa12",
  "redial_install_test": "b1a379282912eabc4f7aff3279a89f5dcd108f756fec61f012d94d83818f0677",
  "redial_stage_reference": "31264e9120f171f8124df51f207c7e82a7de8d7b1599c332ad91f8963954cdeb",
  "redial_stage_peer": "7ca233543807726ccdd96b687a5f9fb72ab93538b8259784a886b2ae8fc8f074",
  "redial_transaction": "3ea645cb6207a2f4341ce98462509f8fccb15d4fac81abf134a78b9b3e2535e6"
};
const form=JSON.stringify, same=(a,b)=>form(a)===form(b), total=a=>a.reduce((s,v)=>s+v,0);
function need(b,k){if(!b)throw Error(k)}
function unpack(s) {
  let z=0,n=0,v=[];
  for(const c of s){
    const x="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".indexOf(c);
    need(x>=0,"base64");z=(z<<6)|x;n+=6;
    if(n>=8){n-=8;v.push(z>>n);z&=(1<<n)-1}
  }
  need(n===0,"length");return v;
}
function project(packet,sha){
  const {v,old,patch,queries,lex}=packet, raw=unpack(old), edits=unpack(patch);
  const names=new Map(lex.map(([id,t,x])=>[id,[t,x]]));
  need(v===1&&raw.length===12204&&edits.length===42&&names.size===345&&queries.length===26,"shape");
  function label(i,t){const pair=names.get(i);need(pair&&pair[0]===t,"kind");return pair[1]}
  const routes=[],weights=[],plans=[],changed=[],undo=[];
  let trace="",calls=0,previous=[],active;
  for(let g=0;g<3;g++){
    if(g===1)for(let j=0;j<3;j++){
      const at=j*14,id=edits[at]+edits[at+1]*256;
      need(id===j+2,"patch address");
      const dst=(id-1)*12;
      undo.push([dst,raw.splice(dst,12,...edits.slice(at+2,at+14))]);
    }
    if(g===2)for(const [i,b] of undo.reverse())raw.splice(i,12,...b);
    const fields=[null],data=new DataView(new ArrayBuffer(1017*27*4)),current=[];
    for(let row=1;row<=1017;row++){
      let n=0n;
      for(let i=row*12-1;i>=(row-1)*12;i--)n=n*256n+BigInt(raw[i]);
      const d=[],w=[];
      let a=0,b=0,c=0,e=0;
      for(let j=1;j<=27;j++){
        const u=Number(n%11n);n/=11n;d.push(u);data.setFloat32(4*current.length,u,true);
        if(g===1&&previous[current.length]!==u)changed.push([row,j]);
        current.push(u);
        if(j<=24){
          const x=j%11,y=Math.floor(j/11);
          a+=u;b+=u*x;c+=u*y;e+=u*(x*x+y*y);
          if(j%3===0)w.push(d[j-3]+11*d[j-2]+121*u);
        }
      }
      need(!n&&row===w[0]&&same(d.slice(-3),[a%11,b%11,c%11]),"K parity");
      fields.push([w,[...d,e%11,(b+c)%11]]);
    }
    previous=current;if(g===1)active=fields;
    function visit(i){
      const [w,d]=fields[i];
      if(g===1){
        const j=calls++%24,t=d.slice();t[j]=(t[j]+1)%11;
        trace+=form([[i,...t],[j+1,10,...w.slice(1)]])+"\n";
      }
      return w;
    }
    const lines=[],bins=new Map();
    for(const [i,city] of queries){
      const country=visit(i)[2];
      if(!country)continue;
      const f=visit(country),region=label(f[3],"region");
      lines.push([city,label(country,"country"),region,label(f[4],"money")].join(",")+"\n");
      bins.set(region,1+(bins.get(region)||0));
    }
    const keys=[...bins.keys()].sort(),counts=keys.map(k=>bins.get(k));
    const request=keys.map((k,j)=>[k,100,100+10*counts[j]]),plan=sha(form(request));
    const weight=sha(Array.from(new Uint8Array(data.buffer)));
    weights.push(weight);plans.push(request);
    routes.push({body:sha(lines.join("")),counts,plan,rows:lines.length,total:600+10*lines.length,weight});
  }
  need(same(routes[0],routes[2])&&calls===52&&changed.length===15,"K inverse");
  // Counterfactuals are in-memory arithmetic, never loaded by the producer or a VM.
  // Rebuild parity symbols and the would-be successful repair trace from the words.
  function probe(replace){
    const lines=[],bins=new Map(),out=[];
    function read(i){
      const w=active[i][0].slice();
      if(replace.has(i))w[2]=replace.get(i);
      const wire=w.flatMap(v=>[v%11,Math.floor(v/11)%11,Math.floor(v/121)]);
      let a=0,b=0,c=0,e=0;
      wire.forEach((v,j)=>{
        const x=(j+1)%11,y=Math.floor((j+1)/11);
        a+=v;b+=x*v;c+=y*v;e+=v*(x*x+y*y);
      });
      wire.push(a%11,b%11,c%11,e%11,(b+c)%11);
      if(!replace.has(i))need(same(wire,active[i][1]),"counterfactual wire");
      const p=out.length%24;wire[p]=(wire[p]+1)%11;
      out.push(form([[i,...wire],[p+1,10,...w.slice(1)]])+"\n");return w;
    }
    for(const [i,name] of queries){
      const id=read(i)[2];if(!id)continue;
      const country=read(id),r=label(country[3],"region");
      lines.push([name,label(id,"country"),r,label(country[4],"money")].join(",")+"\n");
      bins.set(r,(bins.get(r)||0)+1);
    }
    const request=[...bins.keys()].sort().map(k=>[k,100,100+10*bins.get(k)]);
    return {body:sha(lines.join("")),plan:sha(form(request)),rows:lines.length,trace:sha(out.join(""))};
  }
  const ref=probe(new Map()),subsets=[],swaps=[];
  need(ref.plan===routes[1].plan&&ref.body===routes[1].body&&ref.trace===sha(trace),"re-encoding");
  for(let m=0;m<8;m++){
    const map=new Map();
    for(let j=0;j<3;j++)if(m&(1<<j))map.set(2+j,0);
    const x=probe(map);subsets.push(x);
    need(x.rows===26-map.size&&((x.plan===ref.plan)===(m===0)),"ablation");
  }
  for(const [i] of queries)for(const [j] of queries)if(i<j){
    const x=probe(new Map([[i,active[j][0][2]],[j,active[i][0][2]]]));
    need(x.plan===ref.plan&&x.rows===26&&((x.body===ref.body)===(x.trace===ref.trace)),"permutation");
    swaps.push(x);
  }
  const controls={ablation_rows:subsets.map(r=>r.rows),
    ablation_plans:new Set(subsets.map(r=>r.plan)).size,ablation_bodies:new Set(subsets.map(r=>r.body)).size,
    same_plan_pairs:swaps.length,changed_body:swaps.filter(r=>r.body!==ref.body).length,
    changed_trace:swaps.filter(r=>r.trace!==ref.trace).length,digest:sha(form([subsets,swaps]))};
  need(controls.ablation_plans===4&&controls.ablation_bodies===8&&controls.same_plan_pairs===325&&
       controls.changed_body===322&&controls.changed_trace===322,"counterfactual reference");
  return {routes,weights,plans,calls,trace:sha(trace),changed,controls};
}
function inventory(a,sha){
  const k=a.kroute_physical,dev=a.kroute_android,h=a.kroute_hia_full,reg=a.regional_hosts;
  const {routes,weights,plans,calls,trace,changed,controls}=project(a.kroute_packet,sha);
  const packet=PINS.kroute_packet,request=plans[1],plan=routes[1].plan;
  need(k.sha256===packet&&k.old.weights===weights[0]&&k.new.weights===weights[1]&&
       same(k.undo,k.new)&&k.edits===changed.length&&same([...new Set(changed.map(x=>x[0]))],k.addresses)&&
       k.decoder.reads===3051&&k.decoder.reject===0&&k.protected===1013949,"physical origin");
  need(dev.exit===0&&dev.reply.packet===packet&&dev.reply.app_launches===0,"K target");
  routes.forEach((x,i)=>{const y=dev.reply.history[i];
    for(const key in x)need(same(x[key],y[key]),"K history "+key)});
  const desk=reg.desktop.reply,mobile=reg.android.reply,pc=a.pcast_cpu,s=pc.source;
  const projections=[0,1,2].map(i=>request.map(([k,x,y])=>[k,x,i===1?y:x,i===1?y-x:0]));
  const states=projections.map(x=>sha(form(x))),totals=projections.map(x=>total(x.map(r=>r[2])));
  need(same(totals,[600,860,600])&&same(states,mobile.digests)&&
       same(states,[desk.before,desk.saved,desk.inverse])&&same(desk.request,request)&&
       desk.plan===plan&&mobile.plan===plan&&same(desk.sums,totals)&&same(mobile.sums,totals),"regional");
  need(s.packet===packet&&s.weight===weights[1]&&s.inverse===weights[2]&&s.trace===trace&&
       s.calls===calls&&s.corrected===calls&&s.steps===calls*420&&s.traps===1&&s.trap_steps===282&&
       s.program===h.program&&s.loaded===h.loaded&&same(s.rows,routes.map(x=>x.rows)),"HIA trace");
  need(pc.schema==="pcast.v1"&&pc.clean.plan===plan&&pc.plan===plan&&same(pc.clean.rows,request)&&
       pc.clean.status==="pass"&&pc.clean.visual_numbers===63&&pc.clean.spoken_digits===54&&
       pc.clean.subtitle_pairs===18&&pc.clean.spoken_headers===18&&pc.half_pcm!==pc.clean.pcm&&
       pc.ledger.all_rows_restored&&same(pc.ledger.totals,totals)&&pc.device_operations===0&&
       pc.mobile_request_only&&pc.removed,"PCAST");
  const app=a.japp_cpu,books=app.workbook.archive_sha256;
  need(app.source===PINS.pcast_cpu&&app.plan===plan&&same(app.digest_states,states)&&
       same(app.totals,totals)&&same(app.generations,[0,1,2])&&new Set(books).size===3&&
       app.hepta.actual_result.sha256===books[1]&&app.hepta.withdrawn&&app.workbook.terminal&&
       app.device_calls===0&&!app.external_grant&&app.removed,"JApp");
  const binding=sha(form([PINS.japp_cpu,plan,books,states,packet]));
  function phone(p,mode){
    need(p.target.mode===mode&&p.app===PINS.japp_cpu&&p.binding===binding&&p.packet===packet&&
         p.plan===plan&&!p.external_authority&&p.paired_rollback_reaccepted===false&&
         p.device_replayed_after_terminal===false&&p.removed&&p.timeline.length===3,"JPhone target");
    if(mode==="android-test")need(p.target.sdk===37&&p.target.abi==="x86_64"&&
      p.target.app_launches===0&&p.simultaneous_rollback_reaccepted===null,"Android scope");
    else need(p.simultaneous_rollback_reaccepted===true,"offline boundary");
    for(const [i,x] of [...p.timeline,p.repair].entries()){
      const j=Math.min(i,2),route=routes[j];
      need(x.stage===j&&x.weight===weights[j]&&x.cities===route.rows&&same(x.counts,route.counts)&&
          x.book===books[j]&&x.state===states[j]&&same(x.rows,projections[j])&&sha(form(x.rows))===x.state&&
          x.terminal_repaired===(i===3)&&same(x.entries,i===3?[0,2]:[0,1,2].slice(0,j+1)),"mobile phase");
    }
  }
  phone(a.jphone_offline,"offline");phone(a.jphone_android,"android-test");
  return {star:k.new.pin,packet,changed,arithmetic_controls:controls,physical_order:[k.new.pin,k.old.pin,k.undo.pin],
          transport:routes,hypothetical_totals:routes.map(x=>x.total),applied_totals:totals,
          request,states,books,binding,program:h.program,trace,calls};
}

// Accommodates this exact batch only. Every increment is < 32768, so at most one shift.
// Order feasible three-bit residues by the binary index, independently of producer rank code.
function stress(delta,stamp){
  const blank=delta.map(()=>[0,0,0]),ids=[],journal=[];
  let cur=blank,first=0,shifts=0,writes=0,bits=0;
  function choices(high,inc){
    const choices=[];
    for(let i=0;i<8;i++){
      const z=high.map((q,k)=>2*q+((i>>k)&1));
      if(z[0]<=65535&&z[0]+inc[0]>65535&&z[0]>=z[1]&&z[1]>=z[2]) choices.push(z);
    }
    return choices;
  }
  for(let n=1;n<=64;n++){
    const tokens=[];
    const next=cur.map((old,i)=>{
      const d=delta[i],shift=+(old[0]+d[0]>65535),high=old.map(x=>x>>shift);
      const list=shift?choices(high,d):[high],code=list.findIndex(x=>same(x,old));
      need(code>=0&&d[0]<32768,"inverse alphabet");
      if(shift&&!first)first=n;
      shifts+=shift;bits+=Math.ceil(Math.log2(list.length));tokens.push([shift,code]);
      return high.map((v,j)=>{
        const t=v+d[j];need(t<=65535,"count overflow");
        for(let k=0;k<16;k+=4)writes+=+((((t^old[j])>>k)&15)!==0);
        return t;
      });
    });
    const pre=stamp(cur),post=stamp(next);
    journal.push([tokens,pre,post]);ids.push(stamp([n,pre,post,0,delta,tokens]));cur=next;
  }
  const peak=cur;
  for(const [tokens,pre,post] of journal.reverse()){
    need(stamp(cur)===post,"inverse head");
    cur=cur.map((r,i)=>{
      const d=delta[i],high=r.map((x,k)=>x-d[k]),[shift,code]=tokens[i];
      return shift?choices(high,d)[code]:high;
    });
    need(stamp(cur)===pre,"inverse order");
  }
  need(same(cur,blank),"not empty");
  return {peak,checks:{first,shifts,rank_bits:bits,writes,transaction_order:stamp(ids),
    final_counts:stamp(peak),retained:total(peak.map(x=>x[0])),seen:64*total(delta.map(x=>x[0])),
    copies:ids.length,undo:journal.length,version:ids.length+journal.length}};
}
function forecast(a,sha,j){
  const stamp=x=>sha(form(x)),f=a.redial_fit.main.forecasts.fixed8,r=a.redial_result,
    l=a.redial_link_live,b=a.redial_persistent,{bank}=b,ph=a.redial_physical,
    z=a.redial_material,t=a.redial_transaction,inst=a.redial_install_test,
    s=a.redial_stage_reference,y=a.redial_stage_peer;
  need(r.train===PINS.redial_fit&&!r.improves&&!r.passed&&f.length===64&&
       stamp(f)===ph.forecasts.fixed8&&ph.readout===stamp(f)&&l.parent===ph.parent&&
       ph.steps.at(-1).pin===bank.parent&&l.port.parent===bank.parent&&l.direct===l.restored,"fixed8");
  for(const k of Object.keys(l))need(same(l[k],b[k]),"live vs persistent "+k);
  need(l.linked.base===stamp(f)&&l.linked.predictions===r.rows.linked.predictions&&
       l.linked.n===r.rows.linked.n&&l.linked.moved===r.rows.linked.moved&&
       l.linked.moved===l.port.edits&&l.port.edits===l.port.restored&&l.port.layers===24&&
       l.port.changed_floats===l.port.undo_floats&&l.port.order_u32le===l.linked.order_u32le&&
       l.port.protection.latent_sha256===bank.legacy,"link port");
  const parent=z.parent,child=z.model;
  need(parent===j.star&&child===bank.trained&&child===t.input&&bank.empty===t.restored,"model chain");
  for(const [i,p] of [inst.forward,inst.backward].entries())need(
      p.source===(i?child:parent)&&p.destination===(i?parent:child)&&p.undo===!!i&&
      p.patch===z.patch&&p.bytes===z.bytes&&p.changed===z.differences,"install");
  const delta=bank.digits.map(d=>{
    need(d.length===12&&d.every(x=>Number.isInteger(x)&&x>=0&&x<16),"nibbles");
    const row=[0,4,8].map(k=>d.slice(k,k+4).reduceRight((n,x)=>16*n+x,0));
    need(row[0]>=row[1]&&row[1]>=row[2],"event inclusion");return row;
  });
  need(delta.length===64&&total(delta.map(x=>x[0]))===bank.exposures&&bank.exposures===l.linked.n&&
       bank.hia.proposals===bank.exposures&&bank.hia.good===bank.hia.updates+bank.exposures&&
       bank.commits===bank.restored&&bank.commits===r.meta.dialogs,"observations");
  const Q=2**32;
  function trial(table){
    // Q*65535 and all differences fit within the exact integer range of Number.
    // Avoid near-integer division by taking the integer remainder first, then flooring.
    return table.map(([n,x,y],i)=>{
      const pair=[x,y].map((v,k)=>{
        const q=f[i][k],d=Q*v-n*q,z=n+16,rem=d%z;
        const step=(d-rem)/z-(rem<0?1:0),cap=Math.floor(Math.min(q,Q-q)/8);
        need(Number.isInteger(q)&&q>0&&q<Q&&Number.isSafeInteger(d),"Q32");
        return q+Math.max(-cap,Math.min(cap,step));
      });
      need(pair[1]>0&&pair[1]<=pair[0]&&pair[0]<Q,"nesting");return pair;
    });
  }
  const p=trial(delta),docs=p.map((v,i)=>({address:i,candidate_q32:v,fixed8_q32:f[i],promoted:false}));
  const diff=(x,y)=>x.filter((v,i)=>!same(v,y[i])).length;
  for(const w of [s,y]){
    const vm=w.receipt.vm;
    need(w.original===stamp(f)&&w.candidate===stamp(p)&&w.outputs===stamp(docs)&&w.prefixes===64&&
         w.changed===diff(f,p)&&w.receipt.weights===child&&w.receipt.actions.integer===t.old_action&&
         vm.base.program===ph.controller.program&&w.stage.additional["redial_bank_hia.json"]===PINS.redial_bank_hia&&
         vm.updates.program===PINS.redial_bank_hia&&vm.updates.source===vm.updates.program,"stage replay");
  }
  need(same(s.stage,y.stage)&&s.receipt.actions.raw!==y.receipt.actions.raw&&
       bank.hia.program===PINS.redial_bank_hia&&bank.hia.program===t.vm.program&&
       t.predictions.program===bank.hia.program,"platform receipts");
  const {peak,checks}=stress(delta,stamp);
  for(const [k,v] of Object.entries(checks))need(v===t[k],"saturation "+k);
  const late=trial(peak);
  need(t.original===stamp(f)&&t.candidate_before===stamp(p)&&t.candidate_after===stamp(late)&&
       diff(p,late)===t.changed_forecasts&&t.vm.updates-t.probes===64*64,"stress readout");
  return {parent,child,patch:z.patch,program:PINS.redial_bank_hia,raw_act:[s,y].map(w=>w.receipt.actions.raw),
    integer_act:t.old_action,points:l.linked.n,moved:l.port.edits,bank_updates:bank.hia.updates,
    base:stamp(f),trial:stamp(p),changed:diff(f,p),outputs:stamp(docs),promoted:0,
    redial_score_passed:r.passed,stress:{...checks,trial:stamp(late),changed:diff(p,late)},
    versioned_models:[[0,bank.empty],[1,child],[64,t.saturated_model],[t.version,t.restored]]};
}

// Closed vocabulary. These arrays select WHOLE, already pinned receipts or immutable slots.
// Reject omissions and unknown claims. Never substitute a matching total for a missing receipt.
function join(a,k,r){
  const claims=["inventory_content","device_sql_test","integer_forecast","host_rollback_control"];
  const recipe={mobile:["jphone_android","jphone_android","jphone_android"],phases:[0,1,2],
    books:[0,1,2],basis:["stock","stock","stock"],source:"star",reader:"redial_stage_reference",
    peer:"redial_stage_peer",modelVersions:[0,1,64,128],claims};
  function check(req){
    need(req&&typeof req==="object"&&same(Object.keys(req).sort(),Object.keys(recipe).sort()),"request");
    for(const k of ["mobile","phases","books","basis","modelVersions"])
      need(Array.isArray(req[k])&&req[k].length===recipe[k].length,"shape");
    const modes={jphone_android:a.jphone_android,jphone_offline:a.jphone_offline};
    for(let i=0;i<3;i++){
      const n=req.mobile[i],g=req.phases[i],b=req.books[i],basis=req.basis[i];
      need(typeof n==="string"&&Object.hasOwn(modes,n)&&[0,1,2,"repair"].includes(g)&&[0,1,2].includes(b),"selector");
      const p=modes[n],x=g==="repair"?p.repair:p.timeline[g];
      need(p.binding===k.binding&&p.target.mode==="android-test","target");
      need(x.stage===i&&x.entries.length===i+1&&!x.terminal_repaired,"generation");
      need(x.book===k.books[b]&&b===i,"archive");
      need(["stock","route"].includes(basis),"basis");
      const t=basis==="stock"?k.applied_totals[i]:k.hypothetical_totals[i];
      need(t===total(x.rows.map(r=>r[2]))&&basis==="stock","ledger");
    }
    need(req.source==="star"||req.source==="trained"||req.source==="saturated","source");
    const weights={star:k.star,trained:r.child,saturated:a.redial_transaction.saturated_model};
    need(weights[req.source]===a.kroute_physical.new.pin,"lineage");
    const stages={redial_stage_reference:a.redial_stage_reference,redial_stage_peer:a.redial_stage_peer};
    for(const [i,n] of [req.reader,req.peer].entries()){
      need(typeof n==="string"&&Object.hasOwn(stages,n),"reader");
      const x=stages[n];need(x.outputs===r.outputs&&x.receipt.actions.integer===r.integer_act,"forecast");
      need(x.receipt.actions.raw===r.raw_act[i],"platform");
    }
    req.modelVersions.forEach((v,i)=>{
      const pair=r.versioned_models.find(([n])=>n===v);
      need(pair&&pair[1]===r.versioned_models[i][1],"model");
      need(v===r.versioned_models[i][0],"epoch");
    });
    need(Array.isArray(req.claims)&&req.claims.length>0&&new Set(req.claims).size===req.claims.length,"claims");
    for(const c of req.claims){
      need(typeof c==="string","claim");
      if(claims.includes(c))continue;
      // No stronger claim can be accepted by this consumer. Reasons report the missing proof.
      const limits={
        inventory_implies_unique_routes:"noninjective_projection",
        one_witnessed_transaction:"no_common_operation",
        same_execution_from_binding:"no_endpoint_run_id",
        mobile_read_workbook:"no_byte_transfer",
        artifact_byte_replay:"deleted_artifacts",
        mobile_vm_execution:"host_vm_only",
        android_full_rollback_impossible:"simultaneous_unmeasured",
        raw_act_identical:"different_float_readouts",
        redial_promotion:"not_promoted",
        independent_64_batches:"repeated_deltas",
        external_permission:"no_grant",
        app_control:"no_app_launch"
      };
      throw Error(Object.hasOwn(limits,c)?limits[c]:"unknown_claim");
    }
    return {accepted:true,claims:req.claims};
  }
  function exercise(){
    const positive=check(recipe),refused=[];
    function reject(name,change,reason){
      let code="";
      try{check({...recipe,...change})}catch(e){code=e.message}
      need(code===reason,"bad refusal "+name+" got "+code);
      refused.push([name,code]);
    }
    reject("offline as Android",{mobile:Array(3).fill("jphone_offline")},"target");
    reject("mixed target phase",{mobile:["jphone_android","jphone_offline","jphone_android"]},"target");
    reject("old snapshot as terminal",{phases:[0,1,0]},"generation");
    reject("repair as normal undo",{phases:[0,1,"repair"]},"generation");
    reject("restored bytes as seed",{books:[2,1,2]},"archive");
    reject("wrong saved book",{books:[0,2,2]},"archive");
    reject("K totals as operations",{basis:["route","route","route"]},"ledger");
    reject("same total wrong ledger",{basis:["stock","route","stock"]},"ledger");
    reject("fitted child as K origin",{source:"trained"},"lineage");
    reject("stress child as K origin",{source:"saturated"},"lineage");
    reject("peer for both platforms",{reader:recipe.peer},"platform");
    reject("swapped platforms",{reader:recipe.peer,peer:recipe.reader},"platform");
    reject("model not at step 1",{modelVersions:[0,64,64,128]},"model");
    reject("zero reused at 128",{modelVersions:[0,1,64,0]},"epoch");
    reject("128 reused at zero",{modelVersions:[128,1,64,128]},"epoch");
    const substitutions=refused.length;
    for(const [key,why] of [
      ["inventory_implies_unique_routes","noninjective_projection"],["one_witnessed_transaction","no_common_operation"],
      ["same_execution_from_binding","no_endpoint_run_id"],["mobile_read_workbook","no_byte_transfer"],
      ["artifact_byte_replay","deleted_artifacts"],["mobile_vm_execution","host_vm_only"],
      ["android_full_rollback_impossible","simultaneous_unmeasured"],["raw_act_identical","different_float_readouts"],
      ["redial_promotion","not_promoted"],["independent_64_batches","repeated_deltas"],
      ["external_permission","no_grant"],["app_control","no_app_launch"],["unlisted","unknown_claim"]
    ])reject(key,{claims:[...claims,key]},why);
    return {positive,substitutions,claim_refusals:refused.length-substitutions,refused};
  }
  return {recipe,check,exercise};
}
function verify(read,sha,mode="",input=""){
  const a={};
  for(const [k,pin] of Object.entries(PINS)){
    const raw=read(k+".json");
    need(sha(raw)===pin,"digest "+k);a[k]=JSON.parse(raw);
  }
  const inventoryReport=inventory(a,sha),forecastReport=forecast(a,sha,inventoryReport);
  const api=join(a,inventoryReport,forecastReport);
  if(mode==="--example")return api.recipe;
  if(mode==="--check"){
    need(input.length<=4096,"size");
    const req=JSON.parse(input);
    need(form(req)===input||form(req)+"\n"===input,"compact unique JSON");
    return api.check(req);
  }
  need(mode==="","mode");
  return {snapshot:SNAPSHOT,files:Object.keys(PINS).length,inventory:inventoryReport,
          forecast:forecastReport,checks:api.exercise()};
}
if(typeof module!=="undefined"&&require.main===module){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
  const read=n=>fs.readFileSync(path.join(__dirname,n),"utf8");
  const sha=x=>crypto.createHash("sha256").update(typeof x==="string"?x:Buffer.from(x)).digest("hex");
  try{
    const mode=process.argv[2]||"";
    need(process.argv.length<=3,"options");
    let raw="";
    if(mode==="--check"){
      const buf=Buffer.alloc(4097);let n=0;
      while(n<buf.length){const k=fs.readSync(0,buf,n,buf.length-n,null);if(!k)break;n+=k}
      need(n<=4096,"size");raw=buf.toString("utf8",0,n);
    }
    console.log(form(verify(read,sha,mode,raw)));
  }catch(e){console.error(form({accepted:false,reason:e instanceof SyntaxError?"json":e.message}));process.exitCode=1}
}
