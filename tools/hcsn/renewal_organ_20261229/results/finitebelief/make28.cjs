'use strict';
// Typed fixtures. JSON arrays become tuples, {list:...} becomes a list, q:U/V becomes Fraction.
function buildCases(sha) {
 const grid=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)),desc=JSON.stringify
 const D=(1n<<63n),q=(u,v=1)=>'q:'+u+'/'+v,Z=q(0),O=q(1),NN='P'
 const original=["07fd188f3957d3d3a42b30550b533aea1b5a2378f3197e2c7aa72adadc9c750d","4c523045275d7a78119bad69af4f492d3e76b7f5cdaf6a82f1f93194c49928a8"]
 const catalog=(n,k)=>grid(n,i=>k+i)
 function one(id){
   const k=+id.slice(1)
   const base=id[0]===NN?(k===7?3:k===5?4:k):(k===16?4:3)
   const n=base===8?8:base===1||base===4?1:2
   const a=base===8?8:1,y=base===8?16:base<=2?1:2
   let prior=base===2?[q(1,3),q(2,3)]:base===6?[q(1,D),q(D-1n,D)]:grid(n,i=>q(1,n))
   let kernel=grid(a,h=>grid(n,x=>grid(n,j=>grid(y,i=>{
     if(base===8)return q(1,128)
     if(base===2)return j===x?Z:O
     if(base===3)return j!==x?Z:q(x===i?3:1,4)
     if(base===6)return j===x&&i===x?O:Z
     return i===0?O:Z
   }))))
   let actions=catalog(a,'a')
   let outcomes=base===3?[['s1','joint0000'],['s1','joint1111']]:grid(y,i=>['s1','y'+i])
   let req={schema:'hepta.exact-finite-belief.request.v1',hidden_states:catalog(n,'x'),actions,outcomes,prior,kernel,
     selected_action:actions.at(-1),observed_outcome:k===4&&id[0]===NN||id==='R16'?null:outcomes[base===6?0:y-1],
     context:{task_sha256:original[1],model_generation_sha256:original[0],
       history_sha256:sha(desc([id,'s0',10])),visible_state:'s0',step:10}}
   switch(id){
    case 'R01':req.extra='invalid';break
    case 'R02':req.selected_action='other';break
    case 'R03':req.observed_outcome=['s1','undeclared'];break
    case 'R04':prior[0]=0.5;break
    case 'R05':kernel[0][0][0][0]=true;break
    case 'R06':prior[0]=q(-1,2);break
    case 'R07':prior[0]=q(1,4);break
    case 'R08':kernel[0][0][0][0]=q(1,2);break
    case 'R09':kernel[0][0][0].pop();break
    case 'R10':req.hidden_states=catalog(9,'x');break
    case 'R11':req.outcomes=outcomes.concat(grid(15,i=>['s1','y'+i]));break
    case 'R12':req.actions=catalog(9,'a');break
    case 'R13':req.outcomes=[outcomes[1],outcomes[1]];break
    case 'R14':prior[0]=q(1,D*2n);break
    case 'R17':req.context.step=true;break
    case 'R18':req.prior={list:prior};break
   }
   function ref(label,v){return sha(desc([id,label,v]))}
   let origins={prior_sha256:ref('prior',req.prior),kernel_sha256:ref('kernel',req.kernel),
     action_sha256:ref('action',req.selected_action),observation_sha256:req.observed_outcome?ref('observation',req.observed_outcome):null}
   if(id==='R15')origins.kernel_sha256=null
   if(id==='R16')origins.observation_sha256=ref('observation',null)
   if(id==='R19')origins.prior_sha256='A'+origins.prior_sha256.slice(1)
   if(id==='R20')origins.observation_sha256=null
   req.origins=origins
   return desc([id,req])+'\n'
 }
 return grid(8,i=>one('P'+String(i+1).padStart(2,'0'))).join('')+grid(20,i=>one('R'+String(i+1).padStart(2,'0'))).join('')
}
if(typeof module!=='undefined'&&module.exports){
 module.exports=buildCases
 if(require.main===module)process.stdout.write(buildCases(s=>require('node:crypto').createHash('sha256').update(s,'utf8').digest('hex')))
}
