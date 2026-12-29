// Verify only published result tables. Does not open any observation or weight file.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
function verify(info,result,cross,vm,second,account,capacity){
  const near=(a,b,e=2e-12)=>Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<e;
  const check=(a,m)=>{if(!a)throw Error(m)};
  const n=628, anchors=Array.from({length:19},(_,j)=>31+32*j);
  const pairs=anchors.reduce((a,j)=>a+n-1-j,0);
  const expected={supervised:609,dispatches:1884,passes:1256,frames:96084,words:7724400,bytes:30897600};
  const mean=a=>a.reduce((x,y)=>x+y,0)/a.length;
  check(info.steps===n&&info.dispatches===expected.dispatches&&info.frames===expected.frames&&info.full_passes===expected.passes,'counts');
  check(info.materialized_bytes===expected.bytes&&info.native.pack_calls===expected.words,'words');
  check(info.supervised.every(v=>v===expected.supervised)&&info.receipt.count===19731&&info.receipt.remain===4&&info.receipt.seals.length===n,'mask');
  check(info.model.parameters===100824092&&info.model.tensors===208&&info.model.size==='0.1B','model');
  check(info.retention.pairs===pairs&&Object.keys(info.retention.anchors).length===19&&info.retention.restored_bytes===19*12*1025*4,'anchors');
  const methods=result.methods;
  check(methods.length===36&&new Set(methods).size===36,'methods');
  check(result.retention.pairs===pairs&&result.retention.comparisons===pairs*12&&result.retention.restored,'retention');
  let maxGap=0,comparisons=0;
  for(let key of methods){
    const x=result.scores[key];
    check(x.leads.length===3&&near(x.mean,mean(x.leads)),'mean');
    for(let i=0;i<3;i++){
      const delta=x.leads[i]-(x.early[i]*64+x.late[i]*(n-64))/n;
      maxGap=Math.max(maxGap,Math.abs(delta));
      check(Math.abs(delta)<1e-11&&x.leads[i]>=0&&x.leads[i]<=1,'split');
    }
  }
  const scopes={
    credit:['analytic','equal','frozen','misroute','opposite','hedge','diag','fast'],
    physical:['continuous','cheap','last','chunk','same_reset','analytic','old','frames','combined'],
    same_hidden:['hidden_continuous','hidden_cheap','hidden_last','hidden_chunk'],
    mixtures:['mix_continuous','mix_cheap','mix_last','mix_chunk','analytic','old','frames','combined'],
    experts:['mix_continuous',...methods.slice(0,12)]
  };
  const gates={};
  for(const [key,[main,...controls]] of Object.entries(scopes)){
    let all=true;
    for(const name of controls){
      const delta=result.scores[name].leads.map((v,i)=>v-result.scores[main].leads[i]);
      const ok=delta.every(v=>v>1e-10)&&mean(delta)>1e-10;
      const d=result.comparisons[key][name];
      check(d.passed===ok&&near(d.mean,mean(delta))&&d.leads.every((v,i)=>near(v,delta[i])),'comparison runtime '+name);
      all=all&&ok;comparisons++;
    }
    gates[key]=all;
  }
  for(const name of info.arms){
    const s=result.retention.branches[name];
    const average=[...s.all_after,...s.final].every(v=>v<=1e-10);
    const points=s.regressions.every(v=>v===0);
    check(s.average_retained===average&&s.pointwise_retained===points&&s.worst.every((v,i)=>(v>1e-10)===(s.regressions[i]>0)),'preservation');
  }
  gates.matched_correction=gates.physical&&gates.same_hidden;
  gates.rollback=result.retention.restored;
  gates.average_retention=result.retention.branches.continuous.average_retained;
  gates.full=Object.values(gates).every(Boolean);
  gates.pointwise_retention=result.retention.branches.continuous.pointwise_retained;
  check(Object.entries(gates).every(([k,v])=>result.passed[k]===v),'gates');
  check(cross.candidates.passed&&cross.coefficients.passed&&cross.candidates.values===n*30&&cross.coefficients.coordinates===n*36&&cross.coefficients.scores===108,'cpp');
  check(vm.grid===info.digest.word_grid&&vm.packed_rows===12*n&&vm.vm_pack_calls===12*n+12&&vm.evidence.counts.reads===n*3&&vm.evidence.counts.writes===info.native.updates.calls+info.native.restore.calls,'vm');
  check(second.checked_full_hashes===12&&second.full_passes===2*n&&second.restorable===19&&second.anchor_reads===info.retention.probes,'second pass');
  for(const [k,v] of Object.entries(second.verified))check(v===info.digest[k],'trace '+k);
  check(capacity.limits.nominal_tunable_directions===35&&Number(capacity.limits.weight_l2)<.47,'capacity');
  for(const branch of ['cheap','last','chunk']){
    const c=account.pairs[branch];
    for(const subset of ['all','early','late','anchor','nonanchor']){
      for(let i=0;i<3;i++){
        const a=key=>c[key][subset].leads[i];
        check(near(a('mixed_change'),a('prediction_component')+a('allocation_component')),'allocation');
        check(near(a('direct_change'),a('analytical_change')+a('primary_numerical_change')-a('control_numerical_change')),'physical');
      }
    }
  }
  return {gates,comparisons,maxGap,retentionReads:pairs*12,words:expected.words};
}

function main(folder) {
  const read=name=>fs.readFileSync(path.join(folder,name+'.json'));
  const digest=buf=>crypto.createHash('sha256').update(buf).digest('hex');
  const names=['ISSUED','RESULT','CROSS','VM','SECOND','ACCOUNT','CAPACITY'];
  const bytes=names.map(read);
  const [info,result,cross,vm,second,account,capacity]=bytes.map(v=>JSON.parse(v.toString('utf8')));
  const h=digest(bytes[0]),s=digest(bytes[1]);
  if(![result.issued,cross.issued,vm.receipt,second.receipt,account.receipt,capacity.receipt].every(v=>v===h))throw Error('issue link');
  if(account.results!==s||cross.scores!==s)throw Error('score link');
  if(result.plan!==info.plan||info.plan!=='16c25bda5a7e960b87e9e90fad9c044d76e75f8d51c2ec936dff8b9f2fac5642'||
     info.sources!=='bd5efce739de13f2774aa54afb79eb325cf63221755c8b2f16b7bb9f41237fe6')throw Error('protocol');
  return {
    source:digest(fs.readFileSync(__filename)),
    inputs:Object.fromEntries(names.map((name,i)=>[name,digest(bytes[i])])),
    reran_backbone:false,
    recomputed_per_event_scores:false,
    ...verify(info,result,cross,vm,second,account,capacity)
  };
}
if(require.main===module)console.log(JSON.stringify(main(process.argv[2]),null,2));
module.exports={verify};
