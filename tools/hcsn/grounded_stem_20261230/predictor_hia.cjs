'use strict';
// Build a closed scalar HIA V9 proposal. No baked-in prediction table or input text.
function graph(){
  const type=(name,type='i64')=>({name,type}), seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
  const params=['user_end','system_end','question','closed','future',...seq(192,i=>'a'+i)];
  const blocks=[];
  let ops=[],constants={},prefix='e';
  function emit(op,args,attrs={}){
    const name=prefix+ops.length;
    ops.push({op,args,attrs,out:[type(name,/^(compare|bool)\./.test(op)?'bool':'i64')]});
    return name;
  }
  const k=n=>constants[n]??(constants[n]=emit('const',[],{value:n}));
  const binary=op=>(x,y)=>emit(op,[x,y]);
  const add=binary('int.add.checked'), mul=binary('int.mul.checked'), div=binary('int.div.checked');
  const ge=binary('compare.ge'),eq=binary('compare.eq'),and=binary('bool.and');
  const sel=(c,x,y)=>emit('select',[c,x,y]);
  const range=(x,l,h)=>and(ge(x,k(l)),ge(k(h),x));
  function branch(id,inputs,test,target,args){
    blocks.push({id,params:inputs.map(x=>type(x)),ops,
      term:{op:'branch',cond:test,then:{target,args},else:{target:'bad',args:[]}}});
    ops=[];constants={};prefix='d';
  }
  let valid=params.slice(0,4).map(x=>range(x,0,1));
  valid.push(range('future',0,2147483647),
    binary('bool.or')(eq('closed',k(1)),eq('future',k(0))));
  for(let i=0;i<192;i++){
    let prior=i%12<2;
    valid.push(range('a'+i,prior?1:0,prior?11:12));
  }
  branch('entry',params,valid.reduce(and),'decode',params);
  const names=seq(params.length,i=>'x'+i);
  const ctx=add(add(mul(k(4),names[0]),mul(k(2),names[1])),names[2]);
  const close=eq(names[3],k(1));
  const label=[ge(names[4],k(1)),ge(names[4],k(3))];
  function digit(start){
    let v=names[start+4];
    for(let j=3;j>=0;j--)v=add(mul(v,k(13)),names[start+j]);
    return v;
  }
  let guards=[],chosen;
  for(let c=0;c<8;c++){
    const pair=[0,1].map(h=>{
      let off=5+12*(8*h+c),p=names[off],q=names[off+1],s=digit(off+2),f=digit(off+7);
      guards.push(eq(add(p,q),k(12)),ge(k(65536),s),ge(k(65536),f));
      return [p,q,s,f];
    });
    guards.push(eq(add(pair[0][2],pair[0][3]),add(pair[1][2],pair[1][3])),
                ge(pair[0][2],pair[1][2]),ge(pair[0][0],pair[1][0]));
    const row=pair.flat();
    if(c===0)chosen=row;
    else{
      let here=eq(ctx,k(c));
      chosen=chosen.map((x,i)=>sel(here,row[i],x));
    }
  }
  // Forecast uses only the current table. Returned digits are a proposed successor.
  const outputs=[ctx],next=[];
  for(let h=0;h<2;h++){
    let [p,q,s,f]=chosen.slice(4*h,4*h+4),S=add(p,s),F=add(q,f),D=add(S,F);
    outputs.push(S,F,D,div(mul(S,k(4294967296)),D));
    for(let i=0;i<2;i++){
      let inc=sel(close,sel(label[h],k(1-i),k(i)),k(0));
      let v=add([s,f][i],inc);
      guards.push(ge(k(65536),v));
      for(let j=0;j<5;j++){
        next.push(binary('int.rem.checked')(v,k(13)));
        if(j<4)v=div(v,k(13));
      }
    }
  }
  const result=outputs.concat(next);
  branch('decode',names,guards.reduce(and),'commit',result);
  const ret=seq(result.length,i=>'z'+i);
  blocks.push({id:'commit',params:ret.map(x=>type(x)),ops:[],term:{op:'ret',values:ret}},
              {id:'bad',params:[],ops:[],term:{op:'trap',code:'bounds'}});
  return {schema:'hepta.hia.program.v9',module:'predictor',exports:['step'],functions:[{
    name:'step',params:params.map(x=>type(x)),returns:ret.map(()=> 'i64'),entry:'entry',
    effects:['trap'],blocks}]};
}

// Independent interpreter for just this graph's scalar subset. It is not the Hepta verifier.
function compile(program=graph()){
  const fn=program.functions[0],blocks=new Map(fn.blocks.map(b=>[b.id,b]));
  const ensure=(ok,e)=>{if(!ok)throw Error(e)};
  ensure(program.schema==='hepta.hia.program.v9'&&fn.name==='step'&&fn.params.length===197&&
     fn.returns.length===29&&JSON.stringify(fn.params)===JSON.stringify(blocks.get(fn.entry).params),'abi');
  const expected={
    'int.add.checked':['i64,i64','i64',(x,y)=>x+y],
    'int.mul.checked':['i64,i64','i64',(x,y)=>x*y],
    'int.div.checked':['i64,i64','i64',(x,y)=>x/y],
    'int.rem.checked':['i64,i64','i64',(x,y)=>x%y],
    'compare.ge':['i64,i64','bool',(x,y)=>x>=y],
    'compare.eq':['i64,i64','bool',(x,y)=>x===y],
    'bool.and':['bool,bool','bool',(x,y)=>x&&y],
    'bool.or':['bool,bool','bool',(x,y)=>x||y],
    'select':['bool,i64,i64','i64',(x,y,z)=>x?y:z]
  };
  const fns={};
  for(let b of blocks.values()){
    let env=new Map(b.params.map((p,i)=>[p.name,[i,p.type]]));
    ensure(env.size===b.params.length,'duplicate');
    let rules=[];
    for(let ins of b.ops){
      let [out]=ins.out;
      ensure(out&&!env.has(out.name)&&ins.out.length===1,'ssa');
      let spec=ins.op==='const'?['','i64',()=>BigInt(ins.attrs.value)]:expected[ins.op];
      ensure(spec&&spec[0]===ins.args.map(x=>env.get(x)[1]).join(',')&&spec[1]===out.type,'opcode');
      rules.push([spec[2],ins.args.map(x=>env.get(x)[0])]);
      env.set(out.name,[env.size,out.type]);
    }
    const t=b.term;
    if(t.op==='branch'){
      ensure(env.get(t.cond)[1]==='bool','cond');
      for(let side of [t.then,t.else]){
        let target=blocks.get(side.target);
        ensure(target.params.length===side.args.length&&target.params.every((p,i)=>p.type===env.get(side.args[i])[1]),'edge');
      }
    }else if(t.op==='ret')ensure(t.values.length===29&&t.values.every(x=>env.get(x)[1]==='i64'),'return');
    else ensure(t.op==='trap'&&t.code==='bounds','trap');
    fns[b.id]=a=>{
      for(let [op,ix] of rules){
        let v=op(...ix.map(i=>a[i]));
        ensure(typeof v==='boolean'||(v>=-(1n<<63n)&&v<(1n<<63n)),'overflow');a.push(v);
      }
      const v=x=>a[env.get(x)[0]];
      if(t.op==='trap')throw Error('bounds');
      if(t.op==='ret')return [null,t.values.map(v)];
      const side=v(t.cond)?t.then:t.else;
      return [side.target,side.args.map(v)];
    };
  }
  return input=>{
    ensure(input.length===fn.params.length&&input.every(Number.isSafeInteger),'input');
    let b='entry',a=input.map(BigInt),fuel=1;
    while(b){
      fuel+=blocks.get(b).ops.length+1;ensure(fuel<=1000000,'budget');
      [b,a]=fns[b](a);
    }
    return {output:a.map(Number),fuel};
  };
}
function canonical(p=graph()){
  return JSON.stringify(p,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
    Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
}
module.exports={graph,compile,canonical};
if(require.main===module)process.stdout.write(canonical());
