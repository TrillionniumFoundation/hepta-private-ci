function referenceHeadCoreInterpreter(program) {
  "use strict";
  let checks=0;
  const need=(ok,label)=>{checks++;if(!ok)throw Error("Core subset rejected: "+label);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const keys=(o,k,label)=>need(o!==null&&typeof o==="object"&&!Array.isArray(o)&&same(Object.keys(o).sort(),k.slice().sort()),label);
  const ident=x=>typeof x==="string"&&/^[A-Za-z_][A-Za-z_0-9]{0,127}$/.test(x)&&!x.startsWith("__hia_");
  const widths={u8:8,u16:16,u32:32,u64:64,usize:64,i8:8,i16:16,i32:32,i64:64,isize:64};
  const ints=new Set(Object.keys(widths)),scalars=new Set([...ints,"bool","unit"]),types=new Set([...scalars,"buffer","readbuf","mutbuf"]);
  const effects=new Set(["alloc","read","write","trap"]),compiled=new Map(),interfaces=new Map();
  const bounds=Object.fromEntries(Object.entries(widths).map(([t,w])=>[t,t[0]==="i"?[-(1n<<BigInt(w-1)),(1n<<BigInt(w-1))-1n]:[0n,(1n<<BigInt(w))-1n]]));
  const range=t=>bounds[t];
  const inRange=(v,t)=>typeof v==="bigint"&&v>=range(t)[0]&&v<=range(t)[1];
  const wrap=(v,t)=>t[0]==="i"?BigInt.asIntN(widths[t],v):BigInt.asUintN(widths[t],v);
  const checked=(v,t)=>{if(!inRange(v,t))throw Error("Core trap: overflow");return v;};
  const assignable=(actual,formal)=>actual===formal||(actual==="mutbuf"&&formal==="readbuf");
  const typed=a=>{need(Array.isArray(a),"typed array");for(const x of a){keys(x,["name","type"],"typed fields");need(ident(x.name)&&types.has(x.type),"typed value");}};
  keys(program,["schema","module","functions"],"program fields");
  need(program.schema==="hepta.hia.program.v6"&&ident(program.module),"fixed Core v6");
  need(Array.isArray(program.functions)&&program.functions.length>0&&program.functions.length<=1024,"functions bounded");
  need(JSON.stringify(program).length<=8*1024*1024,"ASCII wire bound");
  let blockCount=0,operationCount=0,valueCount=0;
  for(const f of program.functions){
    keys(f,["name","params","returns","effects","entry","blocks"],"function fields");
    need(ident(f.name)&&!interfaces.has(f.name)&&!["abort","calloc","malloc","free","memcpy","memmove","memset"].includes(f.name),"function name");
    typed(f.params);need(Array.isArray(f.returns)&&f.returns.every(t=>scalars.has(t)),"scalar results in subset");
    need(Array.isArray(f.effects)&&f.effects.every(x=>effects.has(x))&&new Set(f.effects).size===f.effects.length,"effects");
    need(Array.isArray(f.blocks)&&f.blocks.length>0&&f.blocks.length<=4096,"blocks bounded");
    need(ident(f.entry),"entry identifier");
    interfaces.set(f.name,{params:f.params.map(x=>x.type),returns:f.returns,effects:f.effects});
  }
  function opTypes(ins,at,rt){
    const name=ins.op;let required=[];
    const sig=(a,r)=>need(same(at,a)&&same(rt,r),name+" signature");
    const integerSame=(n)=>{need(at.length===n&&ints.has(at[0])&&at.every(x=>x===at[0])&&same(rt,[at[0]]),name+" integer signature");};
    if(name==="const"){keys(ins.attrs,["value"],"constant attr");need(at.length===0&&rt.length===1&&scalars.has(rt[0]),"constant type");const v=ins.attrs.value,t=rt[0];need(t==="bool"?typeof v==="boolean":t==="unit"?v===null:Number.isSafeInteger(v)&&inRange(BigInt(v),t),"exact constant");}
    else if(/^int\.(add|sub|mul|div|rem|shl|shr)\.checked$/.test(name)){keys(ins.attrs,[],"int attrs");integerSame(2);required=["trap"];}
    else if(name==="int.neg.checked"){keys(ins.attrs,[],"neg attrs");integerSame(1);required=["trap"];}
    else if(/^bit\.(and|or|xor)$/.test(name)){keys(ins.attrs,[],"bit attrs");integerSame(2);}
    else if(name==="bit.not"){keys(ins.attrs,[],"bit attrs");integerSame(1);}
    else if(/^compare\.(eq|ne|lt|le|gt|ge)$/.test(name)){keys(ins.attrs,[],"compare attrs");need(at.length===2&&at[0]===at[1]&&same(rt,["bool"])&&(ints.has(at[0])||(["compare.eq","compare.ne"].includes(name)&&at[0]==="bool")),"comparison signature");}
    else if(/^bool\.(and|or|not)$/.test(name)){keys(ins.attrs,[],"bool attrs");sig(name==="bool.not"?["bool"]:["bool","bool"],["bool"]);}
    else if(name==="int.cast"){keys(ins.attrs,["mode"],"cast attrs");need(at.length===1&&rt.length===1&&ints.has(at[0])&&ints.has(rt[0])&&["checked","wrap"].includes(ins.attrs.mode),"cast signature");if(ins.attrs.mode==="checked")required=["trap"];}
    else if(name==="select"){keys(ins.attrs,[],"select attrs");need(at.length===3&&at[0]==="bool"&&scalars.has(at[1])&&at[1]===at[2]&&same(rt,[at[1]]),"select signature");}
    else if(name==="call"){
      keys(ins.attrs,["function"],"call attrs");const c=interfaces.get(ins.attrs.function);
      need(!!c&&at.length===c.params.length&&at.every((t,i)=>assignable(t,c.params[i]))&&same(rt,c.returns),"callee signature");required=c.effects;
    } else {
      keys(ins.attrs,[],"buffer attrs");
      if(name==="buffer.try_new"){sig(["usize"],["buffer","bool"]);required=["alloc"];}
      else if(name==="buffer.len"){need(at.length===1&&["buffer","readbuf","mutbuf"].includes(at[0])&&same(rt,["usize"]),"len signature");}
      else if(name==="borrow.mut"){need(at.length===1&&["buffer","mutbuf"].includes(at[0])&&same(rt,["mutbuf"]),"mutable borrow");}
      else if(name==="borrow.read"){need(at.length===1&&["buffer","readbuf","mutbuf"].includes(at[0])&&same(rt,["readbuf"]),"read borrow");}
      else if(name==="loan.end"){need(at.length===1&&["readbuf","mutbuf"].includes(at[0])&&rt.length===0,"loan end");}
      else if(name==="owner.drop"){sig(["buffer"],[]);required=["alloc"];}
      else if(name==="buffer.load"){need(at.length===2&&["readbuf","mutbuf"].includes(at[0])&&at[1]==="usize"&&same(rt,["u8"]),"load signature");required=["read","trap"];}
      else if(name==="buffer.store"){sig(["mutbuf","usize","u8"],[]);required=["write","trap"];}
      else if(name==="buffer.copy_range"){sig(["mutbuf","readbuf","usize","usize","usize"],[]);required=["read","write","trap"];}
      else need(false,"unsupported "+name);
    }
    return required;
  }
  for(const f of program.functions){
    const names=new Map(),blocks=new Map(),calls=new Set(),cf={name:f.name,returns:f.returns,params:[],blocks:new Map(),entry:f.entry,slots:0,calls};
    function define(v){need(!names.has(v.name),"unique SSA "+f.name+"/"+v.name);names.set(v.name,{slot:cf.slots++,type:v.type});valueCount++;}
    for(const b of f.blocks){
      keys(b,["id","params","ops","term"],"block fields");need(ident(b.id)&&!blocks.has(b.id),"unique block");
      typed(b.params);for(const v of b.params)define(v);
      need(Array.isArray(b.ops),"instruction list");
      for(const op of b.ops){keys(op,["op","args","out","attrs"],"instruction fields");need(typeof op.op==="string"&&Array.isArray(op.args)&&op.args.every(ident),"instruction arguments");typed(op.out);for(const v of op.out)define(v);}
      blocks.set(b.id,b);blockCount++;operationCount+=b.ops.length;
    }
    need(blocks.has(f.entry)&&same(blocks.get(f.entry).params,f.params),"entry repeated interface");
    cf.params=f.params.map(x=>names.get(x.name).slot);
    for(const b of f.blocks){
      const local=new Set(b.params.map(x=>x.name)),ops=[];
      const resolve=n=>{need(local.has(n),"closed block operand "+f.name+"/"+b.id+"/"+n);return names.get(n);};
      for(const ins of b.ops){
        const av=ins.args.map(resolve),rt=ins.out.map(v=>v.type);
        const req=opTypes(ins,av.map(x=>x.type),rt);need(req.every(e=>f.effects.includes(e)),"declared effect");
        if(ins.op==="call")calls.add(ins.attrs.function);
        const out=ins.out.map(v=>names.get(v.name).slot);
        ops.push({name:ins.op,args:av.map(x=>x.slot),out,types:rt,argTypes:av.map(x=>x.type),attrs:ins.attrs});
        for(const v of ins.out)local.add(v.name);
      }
      const term=b.term;
      function edge(a){
        keys(a,["target","args"],"edge fields");need(a.target!==f.entry&&blocks.has(a.target)&&Array.isArray(a.args),"edge target");
        const dest=blocks.get(a.target),v=a.args.map(resolve);need(v.length===dest.params.length&&v.every((x,i)=>x.type===dest.params[i].type),"edge exact types");
        const resources=v.filter(x=>!scalars.has(x.type)).map(x=>x.slot);need(new Set(resources).size===resources.length,"no resource duplicate on edge");
        return {target:a.target,args:v.map(x=>x.slot)};
      }
      let ct;
      if(term.op==="ret"){keys(term,["op","values"],"ret fields");need(Array.isArray(term.values),"return values");const v=term.values.map(resolve);need(same(v.map(x=>x.type),f.returns),"return types");ct={op:"ret",args:v.map(x=>x.slot)};}
      else if(term.op==="jump"){keys(term,["op","target","args"],"jump fields");ct={op:"jump",edge:edge({target:term.target,args:term.args})};}
      else if(term.op==="branch"){keys(term,["op","cond","then","else"],"branch fields");const c=resolve(term.cond);need(c.type==="bool","branch bool");ct={op:"branch",cond:c.slot,then:edge(term.then),else:edge(term.else)};}
      else need(false,"unsupported terminator");
      cf.blocks.set(b.id,{params:b.params.map(x=>names.get(x.name).slot),ops,term:ct});
    }
    const reached=new Set(),queue=[f.entry];
    while(queue.length){const n=queue.pop();if(reached.has(n))continue;reached.add(n);const t=cf.blocks.get(n).term;if(t.op==="jump")queue.push(t.edge.target);if(t.op==="branch")queue.push(t.then.target,t.else.target);}
    need(reached.size===blocks.size,"all blocks reachable");
    compiled.set(f.name,cf);
  }
  const visited=new Set(),active=new Set();
  function visit(n){need(!active.has(n),"acyclic call graph");if(visited.has(n))return;active.add(n);for(const d of compiled.get(n).calls)visit(d);active.delete(n);visited.add(n);}
  for(const n of compiled.keys())visit(n);
  const structural={checks,functions:compiled.size,blocks:blockCount,operations:operationCount,values:valueCount,official_hia_admission:false,full_static_ownership_verifier:false};
  function alive(c){
    if(!c||typeof c!=="object"||!c.alive||!c.root.alive)throw Error("Core resource: dead capability");
    if(c.children)throw Error("Core resource: suspended parent");
    return c;
  }
  function view(c,write=false){alive(c);if(!["readbuf","mutbuf"].includes(c.kind)||(write&&c.kind!=="mutbuf"))throw Error("Core resource: view permission");return c;}
  function address(c,offset,count=1n){
    if(offset<0n||count<0n||offset>BigInt(c.data.length)||count>BigInt(c.data.length)-offset)throw Error("Core trap: bounds");
    return Number(offset);
  }
  function tick(rt){rt.steps++;if(rt.steps>rt.maxSteps)throw Error("Core evaluator stop: steps");}
  function compileOperation(ins){
    const a=ins.args,o=ins.out,name=ins.name,t=ins.types[0];
    if(name==="const"){const v=t==="bool"||t==="unit"?ins.attrs.value:BigInt(ins.attrs.value);return e=>{e[o[0]]=v;};}
    if(name==="call")return(e,rt)=>{const v=invoke(ins.attrs.function,a.map(i=>e[i]),rt);for(let j=0;j<o.length;j++)e[o[j]]=v[j];};
    if(name==="select")return e=>{e[o[0]]=e[a[0]]?e[a[1]]:e[a[2]];};
    if(name==="int.cast"){const f=ins.attrs.mode==="wrap"?wrap:checked;return e=>{e[o[0]]=f(e[a[0]],t);};}
    if(name==="int.neg.checked")return e=>{e[o[0]]=checked(-e[a[0]],t);};
    if(name==="int.add.checked")return e=>{e[o[0]]=checked(e[a[0]]+e[a[1]],t);};
    if(name==="int.sub.checked")return e=>{e[o[0]]=checked(e[a[0]]-e[a[1]],t);};
    if(name==="int.mul.checked")return e=>{e[o[0]]=checked(e[a[0]]*e[a[1]],t);};
    if(name==="int.div.checked"||name==="int.rem.checked"){
      const remainder=name==="int.rem.checked",low=range(t)[0];
      return e=>{const x=e[a[0]],y=e[a[1]];if(y===0n)throw Error("Core trap: division_by_zero");if(t[0]==="i"&&x===low&&y===-1n)throw Error("Core trap: overflow");e[o[0]]=remainder?x%y:x/y;};
    }
    if(name==="int.shl.checked"||name==="int.shr.checked"){
      const left=name==="int.shl.checked",w=BigInt(widths[t]);
      return e=>{const x=e[a[0]],s=e[a[1]];if(s<0n||s>=w)throw Error("Core trap: overflow");e[o[0]]=wrap(left?x<<s:x>>s,t);};
    }
    if(name==="bit.and")return e=>{e[o[0]]=wrap(e[a[0]]&e[a[1]],t);};
    if(name==="bit.or")return e=>{e[o[0]]=wrap(e[a[0]]|e[a[1]],t);};
    if(name==="bit.xor")return e=>{e[o[0]]=wrap(e[a[0]]^e[a[1]],t);};
    if(name==="bit.not")return e=>{e[o[0]]=wrap(~e[a[0]],t);};
    if(name==="compare.eq")return e=>{e[o[0]]=e[a[0]]===e[a[1]];};
    if(name==="compare.ne")return e=>{e[o[0]]=e[a[0]]!==e[a[1]];};
    if(name==="compare.lt")return e=>{e[o[0]]=e[a[0]]<e[a[1]];};
    if(name==="compare.le")return e=>{e[o[0]]=e[a[0]]<=e[a[1]];};
    if(name==="compare.gt")return e=>{e[o[0]]=e[a[0]]>e[a[1]];};
    if(name==="compare.ge")return e=>{e[o[0]]=e[a[0]]>=e[a[1]];};
    if(name==="bool.and")return e=>{e[o[0]]=e[a[0]]&&e[a[1]];};
    if(name==="bool.or")return e=>{e[o[0]]=e[a[0]]||e[a[1]];};
    if(name==="bool.not")return e=>{e[o[0]]=!e[a[0]];};
    if(name==="buffer.len")return e=>{alive(e[a[0]]);e[o[0]]=BigInt(e[a[0]].data.length);};
    if(name==="buffer.load")return e=>{const c=view(e[a[0]]);e[o[0]]=BigInt(c.data[address(c,e[a[1]])]);};
    if(name==="buffer.store")return e=>{const c=view(e[a[0]],true);c.data[address(c,e[a[1]])]=Number(e[a[2]]);};
    if(name==="buffer.copy_range")return e=>{
      const d=view(e[a[0]],true),s=view(e[a[1]]);if(d.root===s.root||d.data.buffer===s.data.buffer)throw Error("Core resource: distinct roots");
      const di=address(d,e[a[2]],e[a[4]]),si=address(s,e[a[3]],e[a[4]]),n=Number(e[a[4]]);
      d.data.set(s.data.subarray(si,si+n),di);
    };
    if(name==="buffer.try_new")return(e,rt)=>{
      const n=e[a[0]],ok=n<=BigInt(rt.heapLimit-rt.liveBytes),size=ok?Number(n):0;
      const root={data:new Uint8Array(size),alive:true,loans:new Set(),external:false};
      const owner={kind:"buffer",root,data:root.data,alive:true,children:0};
      rt.attempts++;rt.owners++;rt.liveBytes+=size;rt.peakBytes=Math.max(rt.peakBytes,rt.liveBytes);if(size>0)rt.allocations++;
      e[o[0]]=owner;e[o[1]]=ok;
    };
    if(name==="borrow.mut"||name==="borrow.read")return(e,rt)=>{
      const parent=alive(e[a[0]]),kind=name==="borrow.mut"?"mutbuf":"readbuf",root=parent.root;
      if(parent.kind==="buffer"&&root.loans.size)throw Error("Core subset resource: owner already borrowed");
      if(kind==="mutbuf"&&!["buffer","mutbuf"].includes(parent.kind))throw Error("Core resource: readonly source");
      const child={kind,root,data:parent.data,alive:true,children:0,parent,external:false};
      parent.children++;root.loans.add(child);rt.loans++;rt.loansStarted++;e[o[0]]=child;
    };
    if(name==="loan.end")return(e,rt)=>{
      const c=alive(e[a[0]]);if(c.external||!c.parent||!c.root.loans.has(c))throw Error("Core resource: not local loan");
      c.alive=false;c.parent.children--;c.root.loans.delete(c);rt.loans--;rt.loansEnded++;
    };
    if(name==="owner.drop")return(e,rt)=>{
      const c=alive(e[a[0]]);if(c.kind!=="buffer"||c.root.loans.size)throw Error("Core resource: owner not free");
      c.alive=false;c.root.alive=false;rt.owners--;rt.liveBytes-=c.data.length;if(c.data.length)rt.frees++;
    };
    throw Error("uncompiled Core instruction "+name);
  }
  for(const f of compiled.values())for(const b of f.blocks.values())b.code=b.ops.map(compileOperation);
  function invoke(name,args,rt){
    const f=compiled.get(name);if(!f)throw Error("unknown Core function "+name);
    if(args.length!==f.params.length)throw Error("wrong call arity");
    rt.depth++;rt.calls++;rt.maxDepth=Math.max(rt.maxDepth,rt.depth);if(rt.depth>32)throw Error("Core evaluator stop: calls");
    const env=new Array(f.slots);for(let i=0;i<args.length;i++)env[f.params[i]]=args[i];
    let b=f.blocks.get(f.entry);
    for(;;){
      for(const op of b.code){tick(rt);op(env,rt);}
      tick(rt);const t=b.term;
      if(t.op==="ret"){rt.depth--;return t.args.map(i=>env[i]);}
      const edge=t.op==="jump"?t.edge:(env[t.cond]?t.then:t.else),values=edge.args.map(i=>env[i]);
      b=f.blocks.get(edge.target);for(let i=0;i<values.length;i++)env[b.params[i]]=values[i];
    }
  }
  function external(bytes,kind){
    if(!(bytes instanceof Uint8Array))throw Error("external bytes must be Uint8Array");
    const root={data:bytes,alive:true,loans:new Set(),external:true};
    return {kind,root,data:bytes,alive:true,children:0,external:true};
  }
  function run(name,args,options={}){
    const sig=interfaces.get(name);if(!sig||args.length!==sig.params.length)throw Error("entry signature");
    for(let i=0;i<args.length;i++){
      const t=sig.params[i],v=args[i];
      if(ints.has(t)){if(!inRange(v,t))throw Error("external integer type/range");}
      else if(t==="bool"){if(typeof v!=="boolean")throw Error("external bool type");}
      else if(t==="unit"){if(v!==null)throw Error("external unit");}
      else {alive(v);if(!assignable(v.kind,t))throw Error("external capability type");}
    }
    const maxSteps=options.maxSteps===undefined?100000000:options.maxSteps,heapLimit=options.heapLimit===undefined?12356:options.heapLimit;
    if(!Number.isSafeInteger(maxSteps)||maxSteps<1||maxSteps>200000000||!Number.isSafeInteger(heapLimit)||heapLimit<0||heapLimit>1048576)throw Error("interpreter budget");
    const rt={steps:0,maxSteps,heapLimit,depth:0,maxDepth:0,calls:0,attempts:0,allocations:0,frees:0,owners:0,loans:0,loansStarted:0,loansEnded:0,liveBytes:0,peakBytes:0};
    const values=invoke(name,args,rt);
    if(rt.owners!==0||rt.loans!==0||rt.liveBytes!==0||rt.depth!==0||rt.allocations!==rt.frees||rt.loansStarted!==rt.loansEnded)throw Error("Core resource: ordinary return leaks");
    for(let i=0;i<values.length;i++){const t=sig.returns[i];if(ints.has(t)&&!inRange(values[i],t))throw Error("result range");}
    return {values,stats:rt};
  }
  return {structural,readbuf:b=>external(b,"readbuf"),mutbuf:b=>external(b,"mutbuf"),run,
    scope:"Independent BigInt execution of the used closed Core subset; not official verify_program, native execution, ABI pointer validation, or general ownership proof."};
}
