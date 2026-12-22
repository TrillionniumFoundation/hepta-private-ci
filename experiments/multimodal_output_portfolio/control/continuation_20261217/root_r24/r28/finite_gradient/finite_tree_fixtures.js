function finiteNDUFixtures(theta,which){
"use strict";
if(which===undefined)which="shared";
if(!Array.isArray(theta)||theta.length!==4||!theta.every(Number.isFinite))throw Error("four finite fixture parameters");
const D=4,z=()=>Array(D).fill(0),c=v=>({v,d:z()}),x=theta.map((v,k)=>({v,d:z().map((_,j)=>+(j===k))}));
const add=(a,b)=>({v:a.v+b.v,d:a.d.map((u,k)=>u+b.d[k])}),neg=a=>({v:-a.v,d:a.d.map(u=>-u)}),sub=(a,b)=>add(a,neg(b));
const mul=(a,b)=>({v:a.v*b.v,d:a.d.map((u,k)=>u*b.v+a.v*b.d[k])});
const div=(a,b)=>({v:a.v/b.v,d:a.d.map((u,k)=>(u*b.v-a.v*b.d[k])/(b.v*b.v))});
const exp=a=>{const v=Math.exp(a.v);return{v,d:a.d.map(u=>v*u)};};
const sigmoid=a=>div(c(1),add(c(1),exp(neg(a))));
const affine=(bias,coeff)=>coeff.reduce((a,b,k)=>add(a,mul(c(b),x[k])),c(bias));
const leaf=(id,a)=>({id,kind:"leaf",value:a.v,derivative:a.d});
const weights=ws=>({kind:"weights",values:ws.map(a=>a.v),jacobian:ws.map(a=>a.d)});
const policy=(ls,floors)=>({kind:"softmax-floor",logits:ls.map(a=>a.v),jacobian:ls.map(a=>a.d),floors});
if(which==="shared"){
 const nodes=[
  leaf("l0",sigmoid(affine(-0.7,[0.3,0.2,-0.1,0]))),
  leaf("l1",sigmoid(affine(0.2,[-0.4,0.5,0.2,0]))),
  leaf("l2",sigmoid(affine(0.6,[0.2,-0.1,0.7,0]))),
  leaf("l3",sigmoid(affine(-0.2,[0.6,0.1,-0.3,0]))),
  {id:"i0",kind:"decision",publicKey:"algebraic-common-future-A",children:["l0","l1","l2","l3","l0"],
   law:policy([[0.4,0.3,-0.2,1],[-0.2,0.5,0.1,1],[0.7,-0.4,0.2,1],[0.1,0.2,-0.6,1],[-0.3,0.1,0.4,1]].map((a,j)=>affine((j-2)/5,a)),Array(5).fill(1/16))},
  {id:"i1",kind:"decision",publicKey:"algebraic-common-future-B",children:["l1","l2"],
   law:weights([exp(affine(0.1,[0.2,0.1,0.4,1])),exp(affine(-0.2,[-0.1,0.3,-0.2,1]))])}
 ];
 for(let r=0;r<8;r++)nodes.push({id:"r"+r,kind:"decision",publicKey:"external-observable-root-"+r,children:["i0","i1","l3"],
  law:policy([affine((r-3)/10,[0.1*(r+1),-0.2,0.3,1]),affine((3-r)/12,[-0.3,0.05*(r+1),-0.1,1]),affine(0.1,[0.2,-0.1,0.03*r,1])],Array(3).fill(1/32))});
 return {nodes,roots:Array.from({length:8},(_,r)=>({id:"r"+r,weight:1/8})),metadata:{fixture:which,public_model_is_finite_algebraic_only:true,parameter_count:4,shared_shift_parameter:3}};
}
if(which==="partition"){
 const m=[exp(affine(0,[1,0,0,1])),exp(affine(0.2,[0,1,0,1])),exp(affine(-0.3,[0,0,1,1])),exp(affine(0.1,[0.25,-0.5,0,1])),exp(affine(-0.1,[0.2,0,-1,1]))];
 const nodes=[
  leaf("a0",sigmoid(affine(-0.3,[0.2,0.3,0,0]))),leaf("a1",sigmoid(affine(0.4,[-0.1,0,0.2,0]))),
  leaf("b0",sigmoid(affine(0.1,[0,0.1,0.3,0]))),leaf("b1",sigmoid(affine(-0.5,[0.2,0.1,-0.2,0]))),
  leaf("stop",c(0.4)),
  {id:"a",kind:"decision",publicKey:"fixed-visible-class-A",children:["a0","a1"],law:weights([m[0],m[1]])},
  {id:"b",kind:"decision",publicKey:"fixed-visible-class-B",children:["b0","b1"],law:weights([m[2],m[3]])},
  {id:"root",kind:"decision",publicKey:"fixed-visible-parent",children:["a","b","stop"],law:weights([add(m[0],m[1]),add(m[2],m[3]),m[4]])}
 ];
 return {nodes,roots:[{id:"root",weight:1}],metadata:{fixture:which,complete_fixed_public_partition:true,normalization_contributions_at_parent_and_child:true,shared_shift_parameter:3}};
}
if(which==="rational"){
 const t=x[0],a=227/512,b=355/512,delta=1/16,h=v=>9*v/8+v*v*v/64,center=h(a)+delta*delta/4;
 const nodes=[
  leaf("low",add(c(center-delta),mul(c(1/3),t))),
  leaf("high",add(c(center+delta),mul(c(-2/5),t))),
  leaf("right",add(c(b),mul(c(3/7),t))),
  {id:"child",kind:"decision",publicKey:"rational-child",children:["low","high"],law:weights([sub(c(1/2),t),add(c(1/2),t)])},
  {id:"root",kind:"decision",publicKey:"rational-root",children:["child","right"],law:weights([add(c(1/2),mul(c(2),t)),sub(c(1/2),mul(c(2),t))])}
 ];
 return {nodes,roots:[{id:"root",weight:1}],metadata:{fixture:which,exact_at_zero:{child:a,root:0.5},other_three_parameters_constant:true}};
}
throw Error("unknown fixed fixture");
}