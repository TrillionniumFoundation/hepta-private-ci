'use strict';
// Canonical HIA v9, all externally supplied integers guarded before multiplication.
function graph(){
  const C=2147483647;
  const args=['code','a','b','c','d'];
  const params=xs=>xs.map(name=>({name,type:'i64'}));
  function block(id,args,prefix){
    const ops=[];
    function make(op,type,args,attrs={}){
      const name=prefix+ops.length;ops.push({args,attrs,op,out:[{name,type}]});return name;
    }
    const lit=value=>make('const','i64',[],{value});
    const ge=(x,y)=>make('compare.ge','bool',[x,y]);
    const calc=op=>(x,y)=>make('int.'+op+'.checked','i64',[x,y]);
    const sel=(condition,u,v)=>make('select','i64',[condition,u,v]);
    const between=(x,a,b)=>[ge(x,a),ge(b,x)];
    const finish=(checks,target,result)=>{
      const cond=checks.reduce((a,b)=>make('bool.and','bool',[a,b]));
      return {id,ops,params:params(args),term:{cond,else:{args:[],target:'bad'},
        op:'branch',then:{args:result,target}}};
    };
    return {lit,ge,calc,between,sel,finish};
  }
  const g=block('entry',args,'p'),zero=g.lit(0),one=g.lit(1),cap=g.lit(C);
  const entry=g.finish([
    ...g.between('code',zero,g.lit(4)),...g.between('a',zero,cap),...g.between('b',one,cap),
    ...g.between('c',zero,cap),...g.between('d',one,cap)
  ],'work',args);
  const w=block('work',['opid','u','v','x','y'],'w');
  const z=w.lit(0),i=w.lit(1),t=w.lit(C),mul=w.calc('mul');
  const ad=mul('u','y'),bc=mul('v','x'),ac=mul('u','x'),bd=mul('v','y');
  const plus=w.calc('add')(ad,bc),minus=w.calc('sub')(ad,bc);
  const quot=w.calc('div')('u','v'),rem=w.calc('rem')('u','v');
  const sub=w.ge('opid',i),times=w.ge('opid',w.lit(2)),over=w.ge('opid',w.lit(3)),last=w.ge('opid',w.lit(4));
  const n=w.sel(last,quot,w.sel(over,ad,w.sel(times,ac,w.sel(sub,minus,plus))));
  const d=w.sel(last,i,w.sel(over,bc,bd));
  const work=w.finish([...w.between(n,w.sel(last,i,z),t),...w.between(d,i,t),
    w.ge(t,w.sel(times,z,ad)),w.ge(t,w.sel(times,z,bc)),
    w.ge(z,w.sel(last,rem,z)),w.ge(z,w.sel(last,'x',z)),w.ge(i,w.sel(last,'y',i))
  ],'done',[n,d]);
  const done={id:'done',ops:[],params:params(['r','s']),term:{op:'ret',values:['r','s']}};
  const bad={id:'bad',ops:[],params:[],term:{code:'bounds',op:'trap'}};
  const f={blocks:[entry,work,done,bad],effects:['trap'],entry:'entry',name:'ratio',
    params:params(args),returns:['i64','i64']};
  return {exports:['ratio'],functions:[f],module:'rationals',schema:'hepta.hia.program.v9'};
}
module.exports={graph};
if(require.main===module)process.stdout.write(JSON.stringify(graph()));
