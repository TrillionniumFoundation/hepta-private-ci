function buildReferenceHeadHiaCore() {
  "use strict";
  const functions=[],byName=new Map();
  const scalarTypes=new Set(["bool","u8","u32","u64","i32","i64","usize"]);
  const effects=["trap"];
  function fn(name,signature,returns,fx=effects){
    if(byName.has(name))throw Error("duplicate function");
    let serial=0;
    const f={name,params:[],returns,effects:fx.slice(),entry:"entry",blocks:[]};
    const defs=new Map();
    function value(type,hint="v"){
      const name=hint+"_"+serial++;
      const r={name,type};defs.set(name,type);return r;
    }
    function block(id,types){
      if(f.blocks.some(x=>x.id===id))throw Error("duplicate block");
      const ps=types.map(([hint,type])=>value(type,hint));
      const b={id,params:ps,ops:[],term:null};f.blocks.push(b);
      const api={b,p:Object.fromEntries(types.map(([hint],i)=>[hint,ps[i]])),
        op(op,args,types,attrs={}){
          if(b.term)throw Error("operation after terminator");
          const outs=(Array.isArray(types)?types:[types]).filter(x=>x!==null).map(t=>value(t));
          b.ops.push({op,args:args.map(x=>x.name),out:outs,attrs});
          return Array.isArray(types)?outs:outs[0];
        },
        c(n,type="u32"){
          if(typeof n==="number"&&!Number.isSafeInteger(n))throw Error("unsafe JSON integer");
          return api.op("const",[],type,{value:n});
        },
        cast(x,type,mode="checked"){return api.op("int.cast",[x],type,{mode});},
        bin(op,a,bv,type=a.type){return api.op(op,[a,bv],type);},
        cmp(op,a,bv){return api.op("compare."+op,[a,bv],"bool");},
        select(c,a,bv){if(a.type!==bv.type)throw Error("select type");return api.op("select",[c,a,bv],a.type);},
        call(name,args,types){return api.op("call",args,types,{function:name});},
        go(target,args){if(b.term)throw Error("two terminators");b.term={op:"jump",target:target.b.id,args:args.map(x=>x.name)};},
        br(cond,yes,yesArgs,no,noArgs){if(b.term)throw Error("two terminators");b.term={op:"branch",cond:cond.name,then:{target:yes.b.id,args:yesArgs.map(x=>x.name)},else:{target:no.b.id,args:noArgs.map(x=>x.name)}};},
        ret(args){if(b.term)throw Error("two terminators");b.term={op:"ret",values:args.map(x=>x.name)};},
        trap(code){b.term={op:"trap",code};}
      };
      return api;
    }
    const entry=block("entry",signature);f.params=entry.b.params.slice();
    functions.push(f);byName.set(name,f);
    return {f,entry,block,defs};
  }
  function bin(b,op,a,v){return b.bin("int."+op+".checked",a,v);}
  function bit(b,op,a,v){return b.bin("bit."+op,a,v);}
  function bitconst(b,op,a,n){return bit(b,op,a,b.c(n,a.type));}
  function err(b,status){b.ret([b.c(0),b.c(status)]);}
  function result(b,word){b.ret([word,b.c(0)]);}
  function finite(b,x){
    const field=bitconst(b,"and",bin(b,"shr",x,b.c(23)),255);
    return b.cmp("ne",field,b.c(255));
  }
  function finite2(b,a,v){return b.bin("bool.and",finite(b,a),finite(b,v),"bool");}

  {
    const F=fn("rne_topbit",[["input","u64"]],["u32","u32"]);
    const e=F.entry,h=F.block("loop",[["n","u64"],["index","u32"]]),
      step=F.block("step",[["n","u64"],["index","u32"]]),done=F.block("done",[["index","u32"]]);
    e.go(h,[e.p.input,e.c(0)]);
    h.br(h.cmp("gt",h.p.n,h.c(1,"u64")),step,[h.p.n,h.p.index],done,[h.p.index]);
    step.go(h,[bin(step,"shr",step.p.n,step.c(1,"u64")),bin(step,"add",step.p.index,step.c(1))]);
    result(done,done.p.index);
  }
  {
    const F=fn("rne_parts",[["word","u32"]],["bool","u64","i32"]);
    const b=F.entry,x=b.p.word;
    const sign=b.cmp("ne",bitconst(b,"and",x,2147483648),b.c(0));
    const field=bitconst(b,"and",bin(b,"shr",x,b.c(23)),255);
    const fraction=bitconst(b,"and",x,8388607);
    const normal=b.cmp("ne",field,b.c(0));
    const mantissa=b.select(normal,bitconst(b,"or",fraction,8388608),fraction);
    const exponent=b.select(normal,bin(b,"sub",b.cast(field,"i32"),b.c(150,"i32")),b.c(-149,"i32"));
    b.ret([sign,b.cast(mantissa,"u64"),exponent]);
  }
  {
    const F=fn("rne_right_even",[["value","u64"],["shift","u32"]],["u64","u32"]);
    const e=F.entry,zero=F.block("zero",[["value","u64"]]),
      nonzero=F.block("nonzero",[["value","u64"],["shift","u32"]]),
      huge=F.block("huge",[]),notHuge=F.block("not_huge",[["value","u64"],["shift","u32"]]),
      sixty=F.block("sixty",[["value","u64"]]),ordinary=F.block("ordinary",[["value","u64"],["shift","u32"]]);
    e.br(e.cmp("eq",e.p.shift,e.c(0)),zero,[e.p.value],nonzero,[e.p.value,e.p.shift]);
    zero.ret([zero.p.value,zero.c(0)]);
    nonzero.br(nonzero.cmp("gt",nonzero.p.shift,nonzero.c(64)),huge,[],notHuge,[nonzero.p.value,nonzero.p.shift]);
    huge.ret([huge.c(0,"u64"),huge.c(0)]);
    notHuge.br(notHuge.cmp("eq",notHuge.p.shift,notHuge.c(64)),sixty,[notHuge.p.value],ordinary,[notHuge.p.value,notHuge.p.shift]);
    const half64=bin(sixty,"shl",sixty.c(1,"u64"),sixty.c(63,"u64"));
    sixty.ret([sixty.select(sixty.cmp("gt",sixty.p.value,half64),sixty.c(1,"u64"),sixty.c(0,"u64")),sixty.c(0)]);
    const b=ordinary,s=b.cast(b.p.shift,"u64"),one=b.c(1,"u64"),zero64=b.c(0,"u64");
    const quotient=bin(b,"shr",b.p.value,s);
    const mask=bin(b,"sub",bin(b,"shl",one,s),one),remainder=bit(b,"and",b.p.value,mask);
    const half=bin(b,"shl",one,bin(b,"sub",s,one));
    const odd=b.cmp("ne",bit(b,"and",quotient,one),zero64);
    const tie=b.bin("bool.and",b.cmp("eq",remainder,half),odd,"bool");
    const up=b.bin("bool.or",b.cmp("gt",remainder,half),tie,"bool");
    b.ret([bin(b,"add",quotient,b.select(up,one,zero64)),b.c(0)]);
  }
  {
    const F=fn("rne_ratio_even",[["numerator","u64"],["denominator","u64"]],["u64","u32"]);
    const b=F.entry,q=bin(b,"div",b.p.numerator,b.p.denominator),r=bin(b,"rem",b.p.numerator,b.p.denominator);
    const complement=bin(b,"sub",b.p.denominator,r),one=b.c(1,"u64"),zero=b.c(0,"u64");
    const tie=b.bin("bool.and",b.cmp("eq",r,complement),b.cmp("ne",bit(b,"and",q,one),zero),"bool");
    const up=b.bin("bool.or",b.cmp("gt",r,complement),tie,"bool");
    b.ret([bin(b,"add",q,b.select(up,one,zero)),b.c(0)]);
  }
  {
    const F=fn("rne_encode",[["sign","bool"],["magnitude","u64"],["exponent","i32"]],["u32","u32"]);
    const e=F.entry,z=F.block("zero",[["sign","bool"]]),
      n=F.block("nonzero",[["sign","bool"],["m","u64"],["exponent","i32"]]),
      overflow=F.block("overflow",[]),
      range=F.block("range",[["sign","bool"],["m","u64"],["exponent","i32"],["power","i32"],["top","u32"]]),
      normal=F.block("normal",[["sign","bool"],["m","u64"],["power","i32"],["top","u32"]]),
      nr=F.block("normal_right",[["sign","bool"],["m","u64"],["power","i32"],["top","u32"]]),
      nl=F.block("normal_left",[["sign","bool"],["m","u64"],["power","i32"],["top","u32"]]),
      rounded=F.block("rounded",[["sign","bool"],["mantissa","u64"],["power","i32"]]),
      carry=F.block("carry",[["sign","bool"],["mantissa","u64"],["power","i32"]]),
      packCheck=F.block("pack_check",[["sign","bool"],["mantissa","u64"],["power","i32"]]),
      pack=F.block("pack",[["sign","bool"],["mantissa","u64"],["power","i32"]]),
      sub=F.block("subnormal",[["sign","bool"],["m","u64"],["exponent","i32"]]),
      sr=F.block("sub_right",[["sign","bool"],["m","u64"],["shift","i32"]]),
      sl=F.block("sub_left",[["sign","bool"],["m","u64"],["shift","i32"]]),
      sp=F.block("sub_pack",[["sign","bool"],["mantissa","u64"]]);
    e.br(e.cmp("eq",e.p.magnitude,e.c(0,"u64")),z,[e.p.sign],n,[e.p.sign,e.p.magnitude,e.p.exponent]);
    result(z,z.select(z.p.sign,z.c(2147483648),z.c(0)));
    const top=n.call("rne_topbit",[n.p.m],["u32","u32"])[0];
    const power=bin(n,"add",n.cast(top,"i32"),n.p.exponent);
    n.br(n.cmp("gt",power,n.c(127,"i32")),overflow,[],range,[n.p.sign,n.p.m,n.p.exponent,power,top]);
    err(overflow,2);
    range.br(range.cmp("ge",range.p.power,range.c(-126,"i32")),normal,
      [range.p.sign,range.p.m,range.p.power,range.p.top],sub,[range.p.sign,range.p.m,range.p.exponent]);
    normal.br(normal.cmp("gt",normal.p.top,normal.c(23)),nr,
      [normal.p.sign,normal.p.m,normal.p.power,normal.p.top],nl,
      [normal.p.sign,normal.p.m,normal.p.power,normal.p.top]);
    const mr=nr.call("rne_right_even",[nr.p.m,bin(nr,"sub",nr.p.top,nr.c(23))],["u64","u32"])[0];
    nr.go(rounded,[nr.p.sign,mr,nr.p.power]);
    const ml=bin(nl,"shl",nl.p.m,nl.cast(bin(nl,"sub",nl.c(23),nl.p.top),"u64"));
    nl.go(rounded,[nl.p.sign,ml,nl.p.power]);
    rounded.br(rounded.cmp("eq",rounded.p.mantissa,rounded.c(16777216,"u64")),carry,
      [rounded.p.sign,rounded.p.mantissa,rounded.p.power],packCheck,[rounded.p.sign,rounded.p.mantissa,rounded.p.power]);
    carry.go(packCheck,[carry.p.sign,bin(carry,"shr",carry.p.mantissa,carry.c(1,"u64")),bin(carry,"add",carry.p.power,carry.c(1,"i32"))]);
    packCheck.br(packCheck.cmp("gt",packCheck.p.power,packCheck.c(127,"i32")),overflow,[],pack,
      [packCheck.p.sign,packCheck.p.mantissa,packCheck.p.power]);
    const field=bin(pack,"shl",pack.cast(bin(pack,"add",pack.p.power,pack.c(127,"i32")),"u32"),pack.c(23));
    const frac=bitconst(pack,"and",pack.cast(pack.p.mantissa,"u32"),8388607);
    const signWord=pack.select(pack.p.sign,pack.c(2147483648),pack.c(0));
    result(pack,bit(pack,"or",signWord,bit(pack,"or",field,frac)));
    const shift=bin(sub,"sub",sub.c(-149,"i32"),sub.p.exponent);
    sub.br(sub.cmp("gt",shift,sub.c(0,"i32")),sr,[sub.p.sign,sub.p.m,shift],sl,[sub.p.sign,sub.p.m,shift]);
    const sm=sr.call("rne_right_even",[sr.p.m,sr.cast(sr.p.shift,"u32")],["u64","u32"])[0];
    sr.go(sp,[sr.p.sign,sm]);
    const ls=sl.op("int.neg.checked",[sl.p.shift],"i32");
    sl.go(sp,[sl.p.sign,bin(sl,"shl",sl.p.m,sl.cast(ls,"u64"))]);
    result(sp,bit(sp,"or",sp.select(sp.p.sign,sp.c(2147483648),sp.c(0)),sp.cast(sp.p.mantissa,"u32")));
  }
  {
    const F=fn("rne_add_bits",[["a","u32"],["b","u32"]],["u32","u32"]);
    const e=F.entry,bad=F.block("nonfinite",[]),decode=F.block("decode",[["a","u32"],["b","u32"]]);
    const sig=[["a","u32"],["b","u32"],["sa","bool"],["ma","u64"],["ea","i32"],["sb","bool"],["mb","u64"],["eb","i32"]];
    const az=F.block("a_zero",[["sa","bool"],["sb","bool"],["mb","u64"],["b","u32"]]),
      both=F.block("both_zero",[["sa","bool"],["sb","bool"]]),ra=F.block("return_a",[["a","u32"]]),rb=F.block("return_b",[["b","u32"]]),
      an=F.block("a_nonzero",sig),ga=F.block("gap_a",sig),gb=F.block("gap_b",sig),
      aligned=F.block("aligned",[["sa","bool"],["ma","u64"],["ea","i32"],["sb","bool"],["mb","u64"],["eb","i32"]]);
    e.br(finite2(e,e.p.a,e.p.b),decode,[e.p.a,e.p.b],bad,[]);err(bad,1);
    const [sa,ma,ea]=decode.call("rne_parts",[decode.p.a],["bool","u64","i32"]);
    const [sb,mb,eb]=decode.call("rne_parts",[decode.p.b],["bool","u64","i32"]);
    decode.br(decode.cmp("eq",ma,decode.c(0,"u64")),az,[sa,sb,mb,decode.p.b],an,[decode.p.a,decode.p.b,sa,ma,ea,sb,mb,eb]);
    az.br(az.cmp("eq",az.p.mb,az.c(0,"u64")),both,[az.p.sa,az.p.sb],rb,[az.p.b]);
    const negative=both.bin("bool.and",both.p.sa,both.p.sb,"bool");
    result(both,both.select(negative,both.c(2147483648),both.c(0)));result(ra,ra.p.a);result(rb,rb.p.b);
    const carry=b=>sig.map(([k])=>b.p[k]);
    an.br(an.cmp("eq",an.p.mb,an.c(0,"u64")),ra,[an.p.a],ga,carry(an));
    ga.br(ga.cmp("gt",bin(ga,"sub",ga.p.ea,ga.p.eb),ga.c(32,"i32")),ra,[ga.p.a],gb,carry(ga));
    gb.br(gb.cmp("gt",bin(gb,"sub",gb.p.eb,gb.p.ea),gb.c(32,"i32")),rb,[gb.p.b],aligned,[gb.p.sa,gb.p.ma,gb.p.ea,gb.p.sb,gb.p.mb,gb.p.eb]);
    const b=aligned,common=b.select(b.cmp("lt",b.p.ea,b.p.eb),b.p.ea,b.p.eb);
    const aa=b.cast(bin(b,"shl",b.p.ma,b.cast(bin(b,"sub",b.p.ea,common),"u64")),"i64");
    const bb=b.cast(bin(b,"shl",b.p.mb,b.cast(bin(b,"sub",b.p.eb,common),"u64")),"i64");
    const av=b.select(b.p.sa,b.op("int.neg.checked",[aa],"i64"),aa);
    const bv=b.select(b.p.sb,b.op("int.neg.checked",[bb],"i64"),bb);
    const sum=bin(b,"add",av,bv),neg=b.cmp("lt",sum,b.c(0,"i64"));
    const absolute=b.cast(b.select(neg,b.op("int.neg.checked",[sum],"i64"),sum),"u64");
    b.ret(b.call("rne_encode",[neg,absolute,common],["u32","u32"]));
  }
  {
    const F=fn("rne_mul_bits",[["a","u32"],["b","u32"]],["u32","u32"]);
    const e=F.entry,good=F.block("finite",[["a","u32"],["b","u32"]]),bad=F.block("nonfinite",[]);
    e.br(finite2(e,e.p.a,e.p.b),good,[e.p.a,e.p.b],bad,[]);err(bad,1);
    const [sa,ma,ea]=good.call("rne_parts",[good.p.a],["bool","u64","i32"]);
    const [sb,mb,eb]=good.call("rne_parts",[good.p.b],["bool","u64","i32"]);
    good.ret(good.call("rne_encode",[good.cmp("ne",sa,sb),bin(good,"mul",ma,mb),bin(good,"add",ea,eb)],["u32","u32"]));
  }
  {
    const F=fn("rne_div_bits",[["a","u32"],["b","u32"]],["u32","u32"]);
    const e=F.entry,decode=F.block("decode",[["a","u32"],["b","u32"]]),bad=F.block("nonfinite",[]),dz=F.block("division_by_zero",[]),
      zero=F.block("zero",[["sign","bool"]]),overflow=F.block("overflow",[]);
    const base=[["sign","bool"],["ma","u64"],["ea","i32"],["mb","u64"],["eb","i32"]];
    const den=F.block("denominator_nonzero",base),top=F.block("topbits",base);
    const withRp=base.concat([["rp","i32"]]);
    const pos=F.block("ratio_positive",withRp),neg=F.block("ratio_negative",withRp),
      adjust=F.block("ratio_adjust",withRp.concat([["below","bool"]])),
      classify=F.block("classify",withRp.concat([["power","i32"]])),
      normal=F.block("normal",[["sign","bool"],["ma","u64"],["mb","u64"],["rp","i32"],["power","i32"]]),
      sub=F.block("subnormal",base),
      left=F.block("sub_left",[["sign","bool"],["ma","u64"],["mb","u64"],["shift","i32"]]),
      right=F.block("sub_right",[["sign","bool"],["ma","u64"],["mb","u64"],["shift","i32"]]),
      small=F.block("sub_small",[["sign","bool"],["ma","u64"],["mb","u64"],["right","i32"]]),
      ratio=F.block("sub_ratio",[["sign","bool"],["numerator","u64"],["denominator","u64"]]);
    e.br(finite2(e,e.p.a,e.p.b),decode,[e.p.a,e.p.b],bad,[]);
    err(bad,1);err(dz,3);err(overflow,2);result(zero,zero.select(zero.p.sign,zero.c(2147483648),zero.c(0)));
    const [sa,ma,ea]=decode.call("rne_parts",[decode.p.a],["bool","u64","i32"]);
    const [sb,mb,eb]=decode.call("rne_parts",[decode.p.b],["bool","u64","i32"]);
    const sign=decode.cmp("ne",sa,sb);
    decode.br(decode.cmp("eq",mb,decode.c(0,"u64")),dz,[],den,[sign,ma,ea,mb,eb]);
    const vals=(b,sig)=>sig.map(([k])=>b.p[k]);
    den.br(den.cmp("eq",den.p.ma,den.c(0,"u64")),zero,[den.p.sign],top,vals(den,base));
    const ta=top.call("rne_topbit",[top.p.ma],["u32","u32"])[0],tb=top.call("rne_topbit",[top.p.mb],["u32","u32"])[0];
    const rp=bin(top,"sub",top.cast(ta,"i32"),top.cast(tb,"i32"));
    top.br(top.cmp("ge",rp,top.c(0,"i32")),pos,vals(top,base).concat([rp]),neg,vals(top,base).concat([rp]));
    const bp=pos.cmp("lt",pos.p.ma,bin(pos,"shl",pos.p.mb,pos.cast(pos.p.rp,"u64")));
    pos.go(adjust,vals(pos,withRp).concat([bp]));
    const bn=neg.cmp("lt",bin(neg,"shl",neg.p.ma,neg.cast(neg.op("int.neg.checked",[neg.p.rp],"i32"),"u64")),neg.p.mb);
    neg.go(adjust,vals(neg,withRp).concat([bn]));
    const corrected=adjust.select(adjust.p.below,bin(adjust,"sub",adjust.p.rp,adjust.c(1,"i32")),adjust.p.rp);
    const power=bin(adjust,"add",corrected,bin(adjust,"sub",adjust.p.ea,adjust.p.eb));
    adjust.br(adjust.cmp("gt",power,adjust.c(127,"i32")),overflow,[],classify,vals(adjust,base).concat([corrected,power]));
    classify.br(classify.cmp("ge",classify.p.power,classify.c(-126,"i32")),normal,
      [classify.p.sign,classify.p.ma,classify.p.mb,classify.p.rp,classify.p.power],sub,vals(classify,base));
    const numerator=bin(normal,"shl",normal.p.ma,normal.cast(bin(normal,"sub",normal.c(23,"i32"),normal.p.rp),"u64"));
    const rounded=normal.call("rne_ratio_even",[numerator,normal.p.mb],["u64","u32"])[0];
    normal.ret(normal.call("rne_encode",[normal.p.sign,rounded,bin(normal,"sub",normal.p.power,normal.c(23,"i32"))],["u32","u32"]));
    const shift=bin(sub,"add",bin(sub,"sub",sub.p.ea,sub.p.eb),sub.c(149,"i32"));
    sub.br(sub.cmp("ge",shift,sub.c(0,"i32")),left,[sub.p.sign,sub.p.ma,sub.p.mb,shift],right,[sub.p.sign,sub.p.ma,sub.p.mb,shift]);
    left.go(ratio,[left.p.sign,bin(left,"shl",left.p.ma,left.cast(left.p.shift,"u64")),left.p.mb]);
    const rshift=right.op("int.neg.checked",[right.p.shift],"i32");
    right.br(right.cmp("gt",rshift,right.c(24,"i32")),zero,[right.p.sign],small,[right.p.sign,right.p.ma,right.p.mb,rshift]);
    small.go(ratio,[small.p.sign,small.p.ma,bin(small,"shl",small.p.mb,small.cast(small.p.right,"u64"))]);
    const subrounded=ratio.call("rne_ratio_even",[ratio.p.numerator,ratio.p.denominator],["u64","u32"])[0];
    ratio.ret(ratio.call("rne_encode",[ratio.p.sign,subrounded,ratio.c(-149,"i32")],["u32","u32"]));
  }
  {
    const F=fn("rne_rational_tanh_bits",[["x","u32"]],["u32","u32"]);
    const e=F.entry,domain=F.block("domain",[["x","u32"]]),calc=F.block("calc",[["x","u32"]]),
      nonfinite=F.block("nonfinite",[]),outside=F.block("outside",[]),failure=F.block("failure",[["status","u32"]]);
    e.br(finite(e,e.p.x),domain,[e.p.x],nonfinite,[]);
    domain.br(domain.cmp("le",bitconst(domain,"and",domain.p.x,2147483647),domain.c(0x3f900000)),calc,[domain.p.x],outside,[]);
    err(nonfinite,1);err(outside,4);failure.ret([failure.c(0),failure.p.status]);
    function advance(b,id,callee,args,keep,valueName){
      const [value,status]=b.call(callee,args,["u32","u32"]);
      const keys=Object.keys(keep),next=F.block(id,keys.map(k=>[k,keep[k].type]).concat([[valueName,"u32"]]));
      b.br(b.cmp("eq",status,b.c(0)),next,keys.map(k=>keep[k]).concat([value]),failure,[status]);
      return next;
    }
    let b=advance(calc,"square","rne_mul_bits",[calc.p.x,calc.p.x],{x:calc.p.x},"square");
    b=advance(b,"numerator_factor","rne_add_bits",[b.c(0x41d80000),b.p.square],{x:b.p.x,square:b.p.square},"factor");
    b=advance(b,"numerator","rne_mul_bits",[b.p.x,b.p.factor],{square:b.p.square},"numerator");
    b=advance(b,"denominator_term","rne_mul_bits",[b.c(0x41100000),b.p.square],{numerator:b.p.numerator},"term");
    b=advance(b,"denominator","rne_add_bits",[b.c(0x41d80000),b.p.term],{numerator:b.p.numerator},"denominator");
    b.ret(b.call("rne_div_bits",[b.p.numerator,b.p.denominator],["u32","u32"]));
  }
  {
    const F=fn("rne_read_word",[["source","readbuf"],["offset","usize"]],["u32"],["read","trap"]),b=F.entry;
    let word=b.c(0);
    for(let j=0;j<4;j++){
      const offset=bin(b,"add",b.p.offset,b.c(j,"usize"));
      const byte=b.op("buffer.load",[b.p.source,offset],"u8");
      const shifted=bin(b,"shl",b.cast(byte,"u32"),b.c(8*j));
      word=bit(b,"or",word,shifted);
    }
    b.ret([word]);
  }
  {
    const F=fn("rne_write_word",[["target","mutbuf"],["offset","usize"],["word","u32"]],[],["write","trap"]),b=F.entry;
    for(let j=0;j<4;j++){
      const byte=b.cast(bitconst(b,"and",bin(b,"shr",b.p.word,b.c(8*j)),255),"u8");
      b.op("buffer.store",[b.p.target,bin(b,"add",b.p.offset,b.c(j,"usize")),byte],[]);
    }
    b.ret([]);
  }
  {
    const F=fn("rne_affine16",[["weights","readbuf"],["private","readbuf"],["row","usize"],["bias","u32"]],["u32","u32"],["read","trap"]);
    const state=[["weights","readbuf"],["private","readbuf"],["row","usize"],["column","usize"],["sum","u32"]];
    const e=F.entry,loop=F.block("loop",state),body=F.block("body",state),product=F.block("product",state.concat([["product","u32"]])),
      summed=F.block("summed",[["weights","readbuf"],["private","readbuf"],["row","usize"],["column","usize"],["sum","u32"]]),
      done=F.block("done",[["sum","u32"]]),error=F.block("error",[["status","u32"]]);
    e.go(loop,[e.p.weights,e.p.private,e.p.row,e.c(0,"usize"),e.p.bias]);
    const vals=b=>state.map(([k])=>b.p[k]);
    loop.br(loop.cmp("lt",loop.p.column,loop.c(16,"usize")),body,vals(loop),done,[loop.p.sum]);
    result(done,done.p.sum);error.ret([error.c(0),error.p.status]);
    const wOffset=bin(body,"mul",bin(body,"add",bin(body,"mul",body.p.row,body.c(16,"usize")),body.p.column),body.c(4,"usize"));
    const xOffset=bin(body,"mul",body.p.column,body.c(4,"usize"));
    const w=body.call("rne_read_word",[body.p.weights,wOffset],["u32"])[0];
    const x=body.call("rne_read_word",[body.p.private,xOffset],["u32"])[0];
    const [v,status]=body.call("rne_mul_bits",[w,x],["u32","u32"]);
    body.br(body.cmp("eq",status,body.c(0)),product,vals(body).concat([v]),error,[status]);
    const [sum,sstatus]=product.call("rne_add_bits",[product.p.sum,product.p.product],["u32","u32"]);
    product.br(product.cmp("eq",sstatus,product.c(0)),summed,
      [product.p.weights,product.p.private,product.p.row,product.p.column,sum],error,[sstatus]);
    summed.go(loop,[summed.p.weights,summed.p.private,summed.p.row,bin(summed,"add",summed.p.column,summed.c(1,"usize")),summed.p.sum]);
  }
  {
    const F=fn("rne_delta_word",[["index","usize"]],["u32","u32"]);
    const e=F.entry,good=F.block("valid",[["index","usize"]]),bad=F.block("invalid",[]);
    e.br(e.cmp("lt",e.p.index,e.c(16,"usize")),good,[e.p.index],bad,[]);err(bad,5);
    const delta=[0xbd800000,0xbd5dddde,0xbd3bbbbc,0xbd19999a,0xbceeeeef,0xbcaaaaab,0xbc4ccccd,0xbb888889,
      0x3b888889,0x3c4ccccd,0x3caaaaab,0x3ceeeeef,0x3d19999a,0x3d3bbbbc,0x3d5dddde,0x3d800000];
    let word=good.c(0);
    for(let j=15;j>=0;j--)word=good.select(good.cmp("eq",good.p.index,good.c(j,"usize")),good.c(delta[j]),word);
    result(good,word);
  }
  {
    const parameters=[["parameters","readbuf"],["request","readbuf"],["response","mutbuf"]];
    const F=fn("reference_head_rne",parameters,["u32"],["alloc","read","write","trap"]);
    const e=F.entry,shape=F.block("shape_valid",parameters),magic=F.block("magic_valid",parameters);
    const hstate=parameters.concat([["sigma","u32"],["index","usize"]]);
    const hs=F.block("h_loop",hstate),hc=F.block("h_check",hstate),
      hr=F.block("h_range",hstate.concat([["word","u32"]]));
    const ps=F.block("parameter_loop",hstate),pc=F.block("parameter_check",hstate),
      pr=F.block("parameter_range",hstate.concat([["word","u32"]]));
    const allocate=F.block("allocate",parameters.concat([["sigma","u32"]])),
      allocated=F.block("allocated",parameters.concat([["sigma","u32"],["owner","buffer"]])),
      allocationFailed=F.block("allocation_failed",[["owner","buffer"]]);
    const state=parameters.concat([["sigma","u32"],["owner","buffer"],["view","mutbuf"],["index","usize"]]);
    const pl=F.block("private_loop",state),read=F.block("private_read",state),
      delta=F.block("private_delta",state.concat([["h","u32"]])),
      add=F.block("private_add",state.concat([["h","u32"],["delta","u32"]])),
      activate=F.block("private_activate",state.concat([["x","u32"]])),
      write=F.block("private_write",state.concat([["word","u32"]]));
    const imageState=[["parameters","readbuf"],["response","mutbuf"],["owner","buffer"],["view","mutbuf"],["row","usize"]];
    const il=F.block("image_loop",imageState),ib=F.block("image_body",imageState),
      ia=F.block("image_activate",imageState.concat([["sum","u32"]])),
      iw=F.block("image_write",imageState.concat([["word","u32"]]));
    const commit=F.block("commit",[["response","mutbuf"],["owner","buffer"],["view","mutbuf"]]),
      cleanup=F.block("cleanup",[["owner","buffer"],["view","mutbuf"],["status","u32"]]);
    const shapeError=F.block("shape_error",[]),requestError=F.block("request_error",[]),
      nonfinite=F.block("nonfinite",[]),outside=F.block("outside",[]),parameterError=F.block("parameter_error",[]);
    for(const [b,status]of [[shapeError,5],[requestError,6],[nonfinite,1],[outside,4],[parameterError,7]])b.ret([b.c(status)]);
    const vals=(b,sig)=>sig.map(([k])=>b.p[k]);
    const lengths=parameters.map(([k],j)=>e.cmp("eq",e.op("buffer.len",[e.p[k]],"usize"),e.c([208896,72,12292][j],"usize")));
    const shapeOK=e.bin("bool.and",lengths[0],e.bin("bool.and",lengths[1],lengths[2],"bool"),"bool");
    e.br(shapeOK,shape,vals(e,parameters),shapeError,[]);
    const header=shape.call("rne_read_word",[shape.p.request,shape.c(0,"usize")],["u32"])[0];
    shape.br(shape.cmp("eq",header,shape.c(0x31465248)),magic,vals(shape,parameters),requestError,[]);
    const sigma=magic.call("rne_read_word",[magic.p.request,magic.c(4,"usize")],["u32"])[0];
    const s01=magic.bin("bool.or",magic.cmp("eq",sigma,magic.c(0)),magic.cmp("eq",sigma,magic.c(1)),"bool");
    const sigmaOK=magic.bin("bool.or",s01,magic.cmp("eq",sigma,magic.c(4294967295)),"bool");
    magic.br(sigmaOK,hs,vals(magic,parameters).concat([sigma,magic.c(0,"usize")]),requestError,[]);
    hs.br(hs.cmp("lt",hs.p.index,hs.c(16,"usize")),hc,vals(hs,hstate),ps,vals(hs,parameters).concat([hs.p.sigma,hs.c(0,"usize")]));
    const hOffset=bin(hc,"add",hc.c(8,"usize"),bin(hc,"mul",hc.p.index,hc.c(4,"usize")));
    const h=hc.call("rne_read_word",[hc.p.request,hOffset],["u32"])[0];
    hc.br(finite(hc,h),hr,vals(hc,hstate).concat([h]),nonfinite,[]);
    hr.br(hr.cmp("le",bitconst(hr,"and",hr.p.word,2147483647),hr.c(0x3f800000)),hs,
      vals(hr,parameters).concat([hr.p.sigma,bin(hr,"add",hr.p.index,hr.c(1,"usize"))]),outside,[]);
    ps.br(ps.cmp("lt",ps.p.index,ps.c(52224,"usize")),pc,vals(ps,hstate),allocate,vals(ps,parameters).concat([ps.p.sigma]));
    const parameterWord=pc.call("rne_read_word",[pc.p.parameters,bin(pc,"mul",pc.p.index,pc.c(4,"usize"))],["u32"])[0];
    pc.br(finite(pc,parameterWord),pr,vals(pc,hstate).concat([parameterWord]),nonfinite,[]);
    pr.br(pr.cmp("le",bitconst(pr,"and",pr.p.word,2147483647),pr.c(0x40800000)),ps,
      vals(pr,parameters).concat([pr.p.sigma,bin(pr,"add",pr.p.index,pr.c(1,"usize"))]),parameterError,[]);
    const [owner,allocationOK]=allocate.op("buffer.try_new",[allocate.c(12356,"usize")],["buffer","bool"]);
    allocate.br(allocationOK,allocated,vals(allocate,parameters).concat([allocate.p.sigma,owner]),allocationFailed,[owner]);
    allocationFailed.op("owner.drop",[allocationFailed.p.owner],[]);allocationFailed.ret([allocationFailed.c(8)]);
    const view=allocated.op("borrow.mut",[allocated.p.owner],"mutbuf");
    allocated.call("rne_write_word",[view,allocated.c(64,"usize"),allocated.c(0x314f5248)],[]);
    allocated.go(pl,vals(allocated,parameters).concat([allocated.p.sigma,allocated.p.owner,view,allocated.c(0,"usize")]));
    pl.br(pl.cmp("lt",pl.p.index,pl.c(16,"usize")),read,vals(pl,state),il,[pl.p.parameters,pl.p.response,pl.p.owner,pl.p.view,pl.c(0,"usize")]);
    const publicWord=read.call("rne_read_word",[read.p.request,bin(read,"add",read.c(8,"usize"),bin(read,"mul",read.p.index,read.c(4,"usize")))],["u32"])[0];
    read.br(read.cmp("eq",read.p.sigma,read.c(0)),write,vals(read,state).concat([publicWord]),delta,vals(read,state).concat([publicWord]));
    const [deltaWord,deltaStatus]=delta.call("rne_delta_word",[delta.p.index],["u32","u32"]);
    delta.br(delta.cmp("eq",deltaStatus,delta.c(0)),add,vals(delta,state).concat([delta.p.h,deltaWord]),cleanup,[delta.p.owner,delta.p.view,deltaStatus]);
    const signMask=add.select(add.cmp("eq",add.p.sigma,add.c(4294967295)),add.c(2147483648),add.c(0));
    const signedDelta=bit(add,"xor",add.p.delta,signMask);
    const [privateX,addStatus]=add.call("rne_add_bits",[add.p.h,signedDelta],["u32","u32"]);
    add.br(add.cmp("eq",addStatus,add.c(0)),activate,vals(add,state).concat([privateX]),cleanup,[add.p.owner,add.p.view,addStatus]);
    const [privateWord,activationStatus]=activate.call("rne_rational_tanh_bits",[activate.p.x],["u32","u32"]);
    activate.br(activate.cmp("eq",activationStatus,activate.c(0)),write,vals(activate,state).concat([privateWord]),cleanup,[activate.p.owner,activate.p.view,activationStatus]);
    write.call("rne_write_word",[write.p.view,bin(write,"mul",write.p.index,write.c(4,"usize")),write.p.word],[]);
    write.go(pl,vals(write,parameters).concat([write.p.sigma,write.p.owner,write.p.view,bin(write,"add",write.p.index,write.c(1,"usize"))]));
    il.br(il.cmp("lt",il.p.row,il.c(3072,"usize")),ib,vals(il,imageState),commit,[il.p.response,il.p.owner,il.p.view]);
    const bias=ib.call("rne_read_word",[ib.p.parameters,bin(ib,"add",ib.c(196608,"usize"),bin(ib,"mul",ib.p.row,ib.c(4,"usize")))],["u32"])[0];
    const [sum,sumStatus]=ib.call("rne_affine16",[ib.p.parameters,ib.p.view,ib.p.row,bias],["u32","u32"]);
    ib.br(ib.cmp("eq",sumStatus,ib.c(0)),ia,vals(ib,imageState).concat([sum]),cleanup,[ib.p.owner,ib.p.view,sumStatus]);
    const [imageWord,imageStatus]=ia.call("rne_rational_tanh_bits",[ia.p.sum],["u32","u32"]);
    ia.br(ia.cmp("eq",imageStatus,ia.c(0)),iw,vals(ia,imageState).concat([imageWord]),cleanup,[ia.p.owner,ia.p.view,imageStatus]);
    iw.call("rne_write_word",[iw.p.view,bin(iw,"add",iw.c(68,"usize"),bin(iw,"mul",iw.p.row,iw.c(4,"usize"))),iw.p.word],[]);
    iw.go(il,[iw.p.parameters,iw.p.response,iw.p.owner,iw.p.view,bin(iw,"add",iw.p.row,iw.c(1,"usize"))]);
    cleanup.op("loan.end",[cleanup.p.view],[]);cleanup.op("owner.drop",[cleanup.p.owner],[]);cleanup.ret([cleanup.p.status]);
    commit.op("loan.end",[commit.p.view],[]);
    const finalView=commit.op("borrow.read",[commit.p.owner],"readbuf");
    commit.op("buffer.copy_range",[commit.p.response,finalView,commit.c(0,"usize"),commit.c(64,"usize"),commit.c(12292,"usize")],[]);
    commit.op("loan.end",[finalView],[]);commit.op("owner.drop",[commit.p.owner],[]);commit.ret([commit.c(0)]);
  }
  {
    const params=[["request","readbuf"],["response","mutbuf"]];
    const F=fn("reference_primitive_rne",params,["u32"],["read","write","trap"]);
    const e=F.entry,read=F.block("read",params),shapeError=F.block("shape_error",[]),requestError=F.block("request_error",[]);
    const dispatch=[["op","u32"],["a","u32"],["b","u32"],["response","mutbuf"]];
    const d0=F.block("dispatch_add",dispatch),d1=F.block("dispatch_mul",dispatch),d2=F.block("dispatch_div",dispatch),d3=F.block("dispatch_activation",dispatch);
    const args=[["a","u32"],["b","u32"],["response","mutbuf"]];
    const add=F.block("add",args),mul=F.block("mul",args),div=F.block("div",args),act=F.block("activation",args),
      got=F.block("computed",[["response","mutbuf"],["word","u32"],["status","u32"]]),
      commit=F.block("commit",[["response","mutbuf"],["word","u32"]]),error=F.block("error",[["status","u32"]]);
    const n1=e.cmp("eq",e.op("buffer.len",[e.p.request],"usize"),e.c(12,"usize"));
    const n2=e.cmp("eq",e.op("buffer.len",[e.p.response],"usize"),e.c(4,"usize"));
    e.br(e.bin("bool.and",n1,n2,"bool"),read,[e.p.request,e.p.response],shapeError,[]);
    shapeError.ret([shapeError.c(5)]);requestError.ret([requestError.c(6)]);
    const op=read.call("rne_read_word",[read.p.request,read.c(0,"usize")],["u32"])[0];
    const a=read.call("rne_read_word",[read.p.request,read.c(4,"usize")],["u32"])[0];
    const b=read.call("rne_read_word",[read.p.request,read.c(8,"usize")],["u32"])[0];
    read.go(d0,[op,a,b,read.p.response]);
    const vals=(x,sig)=>sig.map(([k])=>x.p[k]);
    d0.br(d0.cmp("eq",d0.p.op,d0.c(0)),add,vals(d0,args),d1,vals(d0,dispatch));
    d1.br(d1.cmp("eq",d1.p.op,d1.c(1)),mul,vals(d1,args),d2,vals(d1,dispatch));
    d2.br(d2.cmp("eq",d2.p.op,d2.c(2)),div,vals(d2,args),d3,vals(d2,dispatch));
    d3.br(d3.cmp("eq",d3.p.op,d3.c(3)),act,vals(d3,args),requestError,[]);
    for(const [block,name,operands] of [[add,"rne_add_bits",["a","b"]],[mul,"rne_mul_bits",["a","b"]],[div,"rne_div_bits",["a","b"]],[act,"rne_rational_tanh_bits",["a"]]]){
      const [value,status]=block.call(name,operands.map(k=>block.p[k]),["u32","u32"]);
      block.go(got,[block.p.response,value,status]);
    }
    got.br(got.cmp("eq",got.p.status,got.c(0)),commit,[got.p.response,got.p.word],error,[got.p.status]);
    error.ret([error.p.status]);
    commit.call("rne_write_word",[commit.p.response,commit.c(0,"usize"),commit.p.word],[]);commit.ret([commit.c(0)]);
  }
  for(const f of functions)for(const b of f.blocks)if(b.term===null)throw Error("unterminated "+f.name+"/"+b.id);
  return {schema:"hepta.hia.program.v6",module:"hepta_reference_head_rne_v1",functions};
}
