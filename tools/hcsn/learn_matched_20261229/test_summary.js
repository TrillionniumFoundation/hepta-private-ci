'use strict';
const {verify}=require('./check_summary.js');
const methods=['last_value','mean144','day','week','fourweek','level','own','shared','ar','var','leader','fast',
  'equal','frozen','misroute','opposite','hedge','analytic','diag','native','old','frames','combined',
  'hidden_cheap','hidden_last','hidden_chunk','hidden_continuous','cheap','last','chunk','continuous','same_reset',
  'mix_cheap','mix_last','mix_chunk','mix_continuous'];
const arms=['cheap','last','chunk','continuous'];
const info={
  dispatches:1884,steps:628,frames:96084,full_passes:1256,materialized_bytes:30897600,
  native:{pack_calls:7724400,updates:{calls:2000},restore:{calls:100}},
  supervised:[609,609,609],receipt:{count:19731,remain:4,seals:new Array(628).fill('sample')},
  model:{parameters:100824092,tensors:208,size:'0.1B'},arms,
  retention:{pairs:5852,anchors:Object.fromEntries(Array.from({length:19},(_,i)=>[31+i*32,true])),
             restored_bytes:19*12*1025*4,probes:'probes'},digest:{word_grid:'grid',rows:'rows'}
};
const triple=x=>[x,x,x];
const specs={credit:['equal','frozen','misroute','opposite','hedge','diag','fast'],
  physical:['cheap','last','chunk','same_reset','analytic','old','frames','combined'],
  same_hidden:['hidden_cheap','hidden_last','hidden_chunk'],
  mixtures:['mix_cheap','mix_last','mix_chunk','analytic','old','frames','combined'],experts:methods.slice(0,12)};
const scores=Object.fromEntries(methods.map(m=>[m,{mean:.25,leads:triple(.25),early:triple(.25),late:triple(.25)}]));
const branches=Object.fromEntries(arms.map(k=>[k,{all_after:triple(0),final:triple(0),worst:triple(0),
      regressions:triple(0),pointwise_retained:true,average_retained:true}]));
const comparisons={};
for(const [k,v] of Object.entries(specs)){
  comparisons[k]=Object.fromEntries(v.map(n=>[n,{mean:0,leads:triple(0),passed:false}]));
}
const passed={credit:false,physical:false,same_hidden:false,mixtures:false,experts:false,
  matched_correction:false,rollback:true,average_retention:true,full:false,pointwise_retention:true};
const result={scores,methods,retention:{comparisons:70224,pairs:5852,restored:true,branches},comparisons,passed};
const cross={candidates:{passed:true,values:18840},coefficients:{passed:true,coordinates:22608,scores:108}};
const vm={grid:'grid',packed_rows:7536,vm_pack_calls:7548,evidence:{counts:{reads:1884,writes:2100}}};
const second={checked_full_hashes:12,full_passes:1256,restorable:19,anchor_reads:'probes',verified:{rows:'rows'}};
const terms=['mixed_change','prediction_component','allocation_component','direct_change','analytical_change',
  'primary_numerical_change','control_numerical_change'];
const split=Object.fromEntries(['all','early','late','anchor','nonanchor'].map(k=>[k,{leads:triple(0)}]));
const account={pairs:Object.fromEntries(arms.slice(0,3).map(k=>[k,Object.fromEntries(terms.map(m=>[m,split]))]))};
const capacity={limits:{nominal_tunable_directions:35,weight_l2:'.4694'}};
const run=()=>verify(info,result,cross,vm,second,account,capacity);
if(run().comparisons!==37)throw Error('count');
let rejected=0;
for(const [object,property,value] of [[passed,'full',true],[scores.last,'mean',.3],
        [vm,'vm_pack_calls',1],[second.verified,'rows','wrong'],[cross.candidates,'values',0],
        [comparisons.physical.cheap,'passed',true],[branches.continuous,'average_retained',false]]){
  const prior=object[property];
  object[property]=value;
  try{run();}catch(error){rejected++;}
  object[property]=prior;
}
if(rejected!==7)throw Error('negative cases');
console.log(JSON.stringify({synthetic:true,comparisons:37,rejected},null,2));
