'use strict';
// Canonical straight-line HIA V9. Every arithmetic operand is bounded in entry.
const canonical=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
  Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
function builder(prefix){
  const ops=[],cached=new Map();
  const emit=(op,args,attrs={})=>{
    const name=prefix+ops.length,type=/^(bool|compare)\./.test(op)?'bool':'i64';
    ops.push({op,args,attrs,out:[{name,type}]});return name;
  };
  const k=n=>{
    if(!cached.has(n))cached.set(n,emit('const',[],{value:n}));
    return cached.get(n);
  };
  const f=kind=>(...v)=>emit(kind,v);
  const eq=f('compare.eq'),gt=f('compare.gt'),ge=f('compare.ge'),sel=f('select');
  const both=(...v)=>v.reduce((a,b)=>emit('bool.and',[a,b]));
  const either=(...v)=>v.reduce((a,b)=>emit('bool.or',[a,b]));
  return {ops,k,eq,gt,ge,sel,both,either,
    add:f('int.add.checked'),sub:f('int.sub.checked'),mul:f('int.mul.checked')};
}
function fn(name,bounds,evaluate){
  const names=Object.keys(bounds),typed=name=>({name,type:'i64'}),fields=names.map(typed);
  const g=builder('g'),b=builder('v');
  const checks=names.map(n=>{
    const [lo,hi]=bounds[n];
    return g.both(g.ge(n,g.k(lo)),g.ge(g.k(hi),n));
  });
  const work=names.map((n,j)=>'x'+j);
  const values=evaluate(b,...work);
  const good=g.both(...checks);
  const entry={id:'entry',params:fields,ops:g.ops,term:{op:'branch',cond:good,
    then:{target:'work',args:names},else:{target:'bad',args:[]}}};
  const body={id:'work',params:work.map(typed),ops:b.ops,term:{op:'ret',values}};
  const bad={id:'bad',params:[],ops:[],term:{op:'trap',code:'bounds'}};
  return {name,params:fields,returns:values.map(()=>'i64'),entry:'entry',effects:['trap'],blocks:[entry,body,bad]};
}
const flag=[0,1],small=[0,1024],metric=[0,2048],delta=[-2048,2048],idx=[0,7];
function program(){
  const read=fn('origin',{stage:flag,exist:[3,4],endpoint:[2,2]},
    ({k,sel,eq,either},s,a,e)=>{
      const ok=either(eq(s,k(1)),eq(a,k(3)));
      return [sel(ok,k(1),k(0)),sel(eq(a,k(3)),k(0),k(4))];
    });
  const update=fn('merge',{gain:delta,loss:metric,peak:metric,wins:metric,defeats:metric,seen:metric,
            size:[1,1024],before:small,after:small,lost:small,multiple:[1,1024]},
    ({k,add,sub,mul,sel,gt,ge,both},gain,loss,peak,wins,defeats,seen,n,a,b,l,m)=>{
      const d=sub(b,a),rows=add(seen,mul(n,m));
      const valid=both(ge(n,a),ge(n,b),ge(a,l),ge(add(d,l),k(0)),ge(n,add(b,l)),ge(k(2048),rows));
      return [sel(valid,k(1),k(0)),add(gain,mul(m,d)),add(loss,mul(m,l)),
              sel(gt(d,peak),d,peak),add(wins,sel(gt(b,a),m,k(0))),
              add(defeats,sel(gt(a,b),m,k(0))),rows];
    });
  const prefer=fn('prefer',{stage:flag,base:[0,4],item:idx,gain:delta,loss:metric,peak:metric,
            wins:metric,defeats:metric,kept:delta,best:idx,lower:metric,bestgain:metric,bestloss:metric},
    ({k,add,sub,sel,gt,ge,eq,both,either},s,base,id,gain,loss,peak,w,l,kept,old,best,net,damage)=>{
      const worst=sub(gain,peak);
      const phase=either(both(eq(s,k(0)),eq(id,k(4)),eq(base,k(0))),
        both(eq(s,k(1)),ge(id,base),gt(add(base,k(4)),id),ge(kept,k(0))));
      const allowed=both(phase,ge(worst,k(2)),ge(w,k(3)),gt(w,l));
      const smaller=either(gt(damage,loss),both(eq(damage,loss),gt(old,id)));
      const more=either(gt(gain,net),both(eq(gain,net),smaller));
      const good=both(allowed,either(gt(worst,best),both(eq(worst,best),more)));
      return [sel(good,id,old),sel(good,worst,best),sel(good,gain,net),sel(good,loss,damage)];
    });
  const patch=fn('patch',{stage:flag,exist:[3,4],endpoint:[2,2],winner:idx},
    ({k,sel,sub,eq,either,both,ge},s,a,e,id)=>{
      const first=eq(s,k(0)),base=sel(eq(a,k(3)),k(0),k(4)),offset=sub(id,base);
      const ok=either(both(first,eq(a,k(3)),either(eq(id,k(0)),eq(id,k(4)))),
        both(eq(s,k(1)),ge(offset,k(0)),ge(k(3),offset)));
      const tail=sel(eq(offset,k(0)),e,sel(eq(offset,k(1)),k(5),sel(eq(offset,k(2)),k(6),k(11))));
      const from=sel(first,a,e),to=sel(first,sel(eq(id,k(4)),k(4),a),tail);
      return [sel(ok,k(1),k(0)),sel(eq(from,to),k(0),k(1)),k(7),sel(first,k(12),k(15)),from,to];
    });
  const functions=[update,read,patch,prefer];
  return {schema:'hepta.hia.program.v9',module:'scope',exports:functions.map(f=>f.name),functions};
}
module.exports={program,canonical};
if(require.main===module)process.stdout.write(canonical(program())+'\n');
