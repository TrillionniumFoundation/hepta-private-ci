'use strict';
// This finite straight-line evaluator is a cross-check. The repository VM is separate.
const {program,canonical}=require('./nh_graph.cjs');
const graph=require('./nh_graph.json');
const feedback=require('./nh_feedback.json');
const {check}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
const algebra={
  'compare.ge':(a,b)=>a>=b,'compare.gt':(a,b)=>a>b,'compare.eq':(a,b)=>a===b,
  'int.add.checked':(a,b)=>a+b,'int.sub.checked':(a,b)=>a-b,'int.mul.checked':(a,b)=>a*b,
  'bool.or':(a,b)=>a||b,'bool.and':(a,b)=>a&&b,'select':(a,b,c)=>a?b:c
};
function call(name,row){
  const fn=graph.functions.find(f=>f.name===name);
  const regs=new Map(),read=k=>{check(regs.has(k),'missing');return regs.get(k)};
  let id=fn.entry,args=row;
  check(args.every(Number.isSafeInteger),'type');
  for(let d=0;d<3;d++){
    const block=fn.blocks.find(b=>b.id===id);
    check(block.params.length===args.length,'arity');
    block.params.forEach((x,i)=>regs.set(x.name,args[i]));
    for(const {op,args,attrs,out} of block.ops){
      const v=op==='const'?attrs.value:algebra[op](...args.map(read));
      check(out.length===1&&(out[0].type==='i64'?Number.isSafeInteger(v):typeof v==='boolean'),'sort');
      regs.set(out[0].name,v);
    }
    const t=block.term;
    if(t.op==='ret')return t.values.map(read);
    if(t.op==='trap')throw Error(t.code);
    check(t.op==='branch','term');
    const hand=read(t.cond)?t.then:t.else;
    id=hand.target;args=hand.args.map(read);
  }
  throw Error('limit');
}
function decide(stage,a,e,data=feedback){
  const [valid,base]=call('origin',[stage,a,e]);
  check(valid===1,'origin');
  const logs=[],hist={};
  let current=[base,0,0,0],calls=1;
  for(const t of (stage?['A','B']:['A'])){
    hist[t]=data[t][base/4].map(groups=>{
      let state=[0,0,0,0,0,0];
      for(const g of groups){
        const [ok,...v]=call('merge',state.concat(g));calls++;
        check(ok===1,'invalid group');state=v;
      }
      return state;
    });
  }
  for(let j=0;j<8;j++){
    const x=hist[stage?'B':'A'][j];
    current=call('prefer',[stage,base,j,...x.slice(0,5),hist.A[j][0],...current]);calls++;
    logs.push(current);
  }
  const p=call('patch',[stage,a,e,current[0]]);calls++;
  check(p[0]===1,'patch');
  return {base,calls,selected:current,patch:p.slice(1),summaries:hist,logs};
}
function verify(){
  check(canonical(program())===JSON.stringify(graph),'builder');
  const A=decide(0,3,2),B=decide(1,A.patch[4],2),skip=decide(1,3,2);
  const f=require('./na_fit.json');
  for(const [j,o] of [A,B].entries()){
    check(digest(o.patch.slice(1))===digest(f.log[j][0]),'patch mismatch');
    const phase=j?'B':'A',z=j?f.second:f.first;
    for(const c of z.audit){
      const [g,l,p,w,d,n]=o.summaries[phase][c.id];
      check(g===c.gain&&l===c.loss&&g-p===c.worst&&w===c.groupWin&&d===c.groupLoss&&
            n===f.history[j].n&&(!j||o.summaries.A[c.id][0]===c.kept),'role count');
    }
  }
  const flat=JSON.parse(JSON.stringify(feedback));
  for(const t of ['A','B'])for(const row of flat[t])for(let j=0;j<8;j++)row[j]=[[1,1,1,0,t==='A'?400:405]];
  check(!decide(0,3,2,flat).patch[0]&&!decide(1,3,2,flat).patch[0]&&!decide(1,4,2,flat).patch[0],'static');
  let traps=0;
  for(const args of [['origin',[0,3,11]],['origin',[2,3,2]],['origin',[1,5,2]],
      ['merge',[0,0,0,0,0,0,1,0,0,0,0]],['patch',[0,3,11,4]]]){
    try{call(...args)}catch(e){if(e.message==='bounds')traps++}
  }
  check(traps===5&&!call('origin',[0,4,2])[0]&&!call('patch',[1,4,2,3])[0],'rejection');
  let count=0,invalid=0;
  for(let n=1;n<=8;n++)for(let a=0;a<=n;a++)for(let b=0;b<=n;b++)for(let l=0;l<=n;l++){
    const [ok,...v]=call('merge',[3,5,2,1,2,15,n,a,b,l,3]);
    const valid=l<=a&&b-a+l>=0&&b+l<=n;
    check(ok===Number(valid),'group validation');
    if(!valid){invalid++;continue}
    check(digest(v)===digest([3+3*(b-a),5+3*l,Math.max(2,b-a),1+3*(b>a),2+3*(a>b),15+3*n]),'count');
    count++;
  }
  let rank=0;
  for(const stage of [0,1])for(const base of stage?[0,4]:[0]){
    for(let id=0;id<8;id++)for(const gain of [-1,1,2,4,6])for(const peak of [0,1,3])
      for(const loss of [0,2])for(const [w,l] of [[1,0],[3,2],[3,3],[4,1]])for(const kept of [-1,0,1]){
        const c=[id,gain-peak,gain,loss],p=[base,2,4,1];
        const y=call('prefer',[stage,base,id,gain,loss,peak,w,l,kept,...p]);
        const eligible=(stage?id>=base&&id<base+4&&kept>=0:id===4)&&c[1]>=2&&w>=3&&w>l;
        const direct=(eligible?[c,p]:[p]).sort((a,b)=>b[1]-a[1]||b[2]-a[2]||a[3]-b[3]||a[0]-b[0])[0];
        check(digest(y)===digest(direct),'rank');rank++;
      }
  }
  const {alternatives}=require('./na_model.cjs'),{aggregate}=require('./nh_feedback.cjs');
  const colors=['black','yellow','blue'],synthetic=[];
  for(const c of colors)for(const x of [0,30]){
    const text=(x?'One tower made of two squares has a ':'A tower of two squares has a ')+c+' circle.';
    const boxes=[[[x,80,'square',c,20],[x,60,'square',c,20]],[],[]];
    const v=alternatives({text,boxes}).v;
    check(v.join('')==='11111010','counterfactual');
    synthetic.push({key:text,hit:v.map(a=>a===0)});
  }
  flat.B=[0,4].map(old=>Array.from({length:8},(_,id)=>aggregate(synthetic,old,id)));
  const effect=[3,4].map(a=>decide(1,a,2,flat).patch);
  check(!effect[0][0]&&effect[1][0]===1&&effect[1][4]===5,'readback action');
  return {A,B,skip,traps,count,invalid,rank,effect};
}
module.exports={verify,decide,call};
if(require.main===module)process.stdout.write(JSON.stringify(verify())+'\n');
