function verifyFullNduLongestDagBudget(input,I){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("NDU DAG budget regression: "+m);};
const pins=Object.fromEntries(Object.entries(input).map(([k,v])=>[k,I.pinText(v)]));
need(pins.oldCore.git_blob==="1d13e38d8b72a14d00b30eae1a8890c38488bd36","whole historical core");
need(pins.newCore.git_blob==="b65c2081714fc07dc75fe94e8bc55b16b0ed3320","whole corrected core");
const delta=JSON.parse(input.delta),anchor=delta.anchor,insert=delta.insert;
const intermediate=input.oldCore.replace(anchor,anchor+insert);
need(input.oldCore.split(anchor).length===2&&I.pinText(intermediate).git_blob===delta.intermediate_depth_only.git_blob,"full exact intermediate longest-depth patch");
const dictionary=intermediate.replace(delta.reverseContainerBefore,delta.reverseContainerAfter);
need(intermediate.split(delta.reverseContainerBefore).length===2&&I.pinText(dictionary).git_blob===delta.intermediate_dictionary_fix.git_blob,"full exact dictionary patch");
need(dictionary.split(delta.scoreEntryAnchor).length===2&&dictionary.replace(delta.scoreEntryAnchor,delta.scoreEntryAnchor+delta.scoreEntryGuard)===input.newCore,"full exact score budget patch");
need(input.newCore.split(insert).length===2&&input.newCore.replace(delta.scoreEntryGuard,"").replace(delta.reverseContainerAfter,delta.reverseContainerBefore).replace(insert,"")===input.oldCore,"full exact inverse all patches");
need(input.oldChecker.replace(delta.checker_only_change.before,delta.checker_only_change.after)===input.newChecker,"checker only changes frozen core identity");
const Old=eval("("+input.oldCore+")")(),New=eval("("+input.newCore+")")();
function fixture(prefix,suffix=64,reverse=false,multiple=false){
 const nodes=[{id:"L",kind:"leaf",value:0.5,derivative:[0]}];
 const decision=(id,children)=>({id,kind:"decision",publicKey:id,children,law:{kind:"weights",values:children.map(()=>1),jacobian:children.map(()=>[0])}});
 for(let k=suffix-1;k>=0;k--)nodes.push(decision("S"+k,[k===suffix-1?"L":"S"+(k+1)]));
 for(let k=prefix-1;k>=0;k--)nodes.push(decision("P"+k,[k===prefix-1?"S0":"P"+(k+1)]));
 let roots;
 if(multiple)roots=[{id:"S0",weight:0.5},{id:"P0",weight:0.5}];
 else{nodes.push(decision("R",reverse?["P0","S0"]:["S0","P0"]));roots=[{id:"R",weight:1}];}
 return{nodes,roots};
}
function depths(tree){
 const nodes=Object.fromEntries(tree.nodes.map(row=>[row.id,row])),out=[];
 function walk(id,n){if(n>300)throw Error("independent fixture path bound");const node=nodes[id];if(node.kind==="leaf")out.push(n);else for(const child of node.children)walk(child,n+1);}
 for(const root of tree.roots)walk(root.id,0);return out;
}
function attempt(C,tree,arm){
 try{return{accepted:true,value:C.evaluate(tree,arm).value};}catch(e){return{accepted:false,error:String(e.message)};}
}
const rows=[];
for(const arm of["mean","ndu"]){
 const shared=fixture(64),pathDepths=depths(shared),before=attempt(Old,shared,arm),after=attempt(New,shared,arm);
 need(Math.max(...pathDepths)===129&&shared.nodes.length===130,"actual full longest path is 129");
 need(before.accepted,"historical cached-suffix bug actually accepts");
 need(!after.accepted&&after.error==="finite NDU: longest root-to-leaf path exceeds budget depth","new longest path gate rejects");
 const reversed=fixture(64,64,true),oldReversed=attempt(Old,reversed,arm),newReversed=attempt(New,reversed,arm);
 need(!oldReversed.accepted&&oldReversed.error==="finite NDU: finite depth and known child","old traversal-order-dependent rejection control");
 need(!newReversed.accepted,"corrected graph rejects opposite traversal order too");
 for(const reverse of[false,true]){
  const edge=fixture(63,64,reverse),oldEdge=attempt(Old,edge,arm),newEdge=attempt(New,edge,arm);
  need(Math.max(...depths(edge))===128,"complete boundary path");
  need(oldEdge.accepted&&newEdge.accepted&&oldEdge.value===newEdge.value,"depth 128 stays admissible with identical value");
 }
 const multi=fixture(65,64,false,true),oldMulti=attempt(Old,multi,arm),newMulti=attempt(New,multi,arm);
 need(Math.max(...depths(multi))===129,"multiple-root longest depth");
 need(oldMulti.accepted&&!newMulti.accepted&&newMulti.error==="finite NDU: longest root-to-leaf path exceeds budget depth","multiple-root cached suffix is not free");
 rows.push({arm,shared_suffix:{node_count:shared.nodes.length,path_depths:pathDepths,before,after},
 reversed_children:{before:oldReversed,after:newReversed},
 depth_128_boundary_both_orders_unchanged:true,multiple_roots:{path_depths:depths(multi),before:oldMulti,after:newMulti}});
}
const reserved=[];
for(const id of["__proto__","constructor","toString"]){
 const tree={nodes:[{id,kind:"leaf",value:0.5,derivative:[1]}],roots:[{id,weight:1}]};
 let before;try{before={accepted:true,gradient:Old.sharedGradient(tree,1).gradient};}catch(e){before={accepted:false,error:String(e.message)};}
 const after=New.sharedGradient(tree,1);
 need(after.gradient.length===1&&after.gradient[0]===1&&Object.hasOwn(after.reverse.terminal_cotangents,id),"accepted arbitrary leaf ID remains an own key");
 if(id==="__proto__")need(!before.accepted&&before.error==="finite NDU: finite shared vector","old reserved-ID failure actually reproduced");
 reserved.push({id,before,after:{accepted:true,gradient:after.gradient,own_terminal_key:true}});
}
const decisionTree={nodes:[
 {id:"L0",kind:"leaf",value:0,derivative:[0]},
 {id:"L1",kind:"leaf",value:1,derivative:[0]},
 {id:"__proto__",kind:"decision",publicKey:"reserved-public-key",children:["L0","L1"],law:{kind:"weights",values:[0.5,0.5],jacobian:[[-1],[1]]}}
],roots:[{id:"__proto__",weight:1}]};
const oldDecision=Old.sharedGradient(decisionTree,1,"mean"),newDecision=New.sharedGradient(decisionTree,1,"mean");
need(!Object.hasOwn(oldDecision.reverse.law_cotangents,"__proto__")&&Object.hasOwn(newDecision.reverse.law_cotangents,"__proto__"),"probability cotangent dictionary retains own reserved key");
need(newDecision.gradient[0]===1,"reserved decision still has complete probability gradient");
function scoreAttempt(C,width,limit){
 const derivative=Array(Number.isInteger(width)&&width>=0&&width<=5000?width:1).fill(0);
 const tree={nodes:[{id:"leaf",kind:"leaf",value:0.5,derivative}],roots:[{id:"leaf",weight:1}]};
 try{const r=C.exactPathScoreExpectation(tree,width,"ndu",limit);return{accepted:true,path_count:r.path_count,gradient_width:r.gradient.length};}
 catch(e){return{accepted:false,error:String(e.message)};}
}
const entry=[];
for(const [label,width,limit,expected]of[
 ["infinite path limit",1,Infinity,"bounded positive integer score path limit"],
 ["fractional path limit",1,1.5,"bounded positive integer score path limit"],
 ["over-limit paths",1,200001,"bounded positive integer score path limit"],
 ["zero path limit",1,0,"bounded positive integer score path limit"],
 ["zero gradient width",0,1,"bounded score Jacobian width"],
 ["over-limit gradient width",4097,1,"bounded score Jacobian width"],
 ["fractional gradient width",1.5,1,"bounded score Jacobian width"],
 ["infinite gradient width",Infinity,1,"bounded score Jacobian width"]
]){
 const before=scoreAttempt(Old,width,limit),after=scoreAttempt(New,width,limit);
 need(!after.accepted&&after.error==="finite NDU: "+expected,"fixed score entry rejects "+label);
 if(["infinite path limit","fractional path limit","over-limit paths","zero gradient width","over-limit gradient width"].includes(label))need(before.accepted,"old score entry actually accepts "+label);
 entry.push({label,parameter_width:String(width),path_limit:String(limit),before,after});
}
const valid=scoreAttempt(New,1,1);need(valid.accepted&&valid.path_count===1&&valid.gradient_width===1,"small valid score entry remains available");
const beforeResult=JSON.parse(input.oldResult),afterResult=JSON.parse(input.newResult);
need(beforeResult.passed&&afterResult.passed&&beforeResult.checks===1501&&afterResult.checks===1501,"old and new complete functional results retained");
const oldPins=beforeResult.input_pins,newPins=afterResult.input_pins;
delete beforeResult.input_pins;delete afterResult.input_pins;
need(JSON.stringify(beforeResult)===JSON.stringify(afterResult),"all mathematical and finite-difference output fields unchanged");
need(JSON.stringify(oldPins.fixtures)===JSON.stringify(newPins.fixtures)&&JSON.stringify(oldPins.finiteProof)===JSON.stringify(newPins.finiteProof),"all other full inputs unchanged");
return{schema:"hepta.finite-ndu-final-bounded-interface-regression.v3",passed:true,checks,input_pins:pins,
 actual_old_counterexample_reproduced:true,complete_longest_path_check:true,rows,reserved_id_counterexamples:reserved,score_entry_counterexamples:entry,own_probability_dictionary_key:true,
 old1501_preserved:true,new1501_mathematical_fields_identical:true,no_native_or_model_execution:true,H_calls:0,ref_changes:0};
}
