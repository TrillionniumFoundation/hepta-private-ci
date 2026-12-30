'use strict';
// Generate only the changed instructions, from an integer radius.
function core(d){
  if(![3,5,7,10,24].includes(d))throw Error('d');
  const g=[3,5,7,10,24].indexOf(d),L=[];
  const emit=(name,value,type='i64')=>{L.push('  '+name+':'+type+' = '+value);return name};
  const c=(n,x)=>emit(n,'const '+x);
  const op=(n,f,a,b)=>emit(n,'int.'+f+'.checked('+a+','+b+')');
  const pick=(n,f,a,b)=>emit(n,'select('+f+','+a+','+b+')');
  const choose=(n,a,b)=>pick(n,'led',a,b);
  const h=c('guardcold',59-d),z=c('guardpulse',89-d);
  const x=choose('guardx','t0xnb','t0xob'),y=choose('guardy',z,h);
  function floor(n,a,X,Y){
    const b=op(n+'m','mul',a,X),r=op(n+'r','add',b,'rnd');
    const q=op(n+'q','div',r,'unit');
    return op(n+'y','add',q,Y);
  }
  const a=(j)=>j===0?'a0':'t'+(j-1)+'aclip';
  const bit=(n,t,v)=>{
    const ok=emit(n+'ok','compare.lt('+v+','+t+')','bool');
    return pick(n+'bit',ok,'lplace','zero');
  };
  let dest;
  if(g<4){
    let t=floor('late0','a0',x,y);
    for(let j=1;j<5;j++)t=floor('late'+j,t,'t0xob',h);
    dest=bit('late',t,'t4aclip');
  }
  for(let j=g-1;j>=0;j--){
    const t=floor('early'+j,a(j),j===0?x:'t0xob',j===0?y:h);
    const b=bit('early'+j,t,a(j+1));
    dest=dest===undefined?b:pick('earlyselect'+j,'flag'+j,b,dest);
  }
  emit('Pactive','compare.gt('+dest+',zero)','bool');
  return L.join('\n');
}
function patch(program,d){
  const start='  gain4:i64 = const 4',stop='  enableB:i64 = select(on,lplace,zero)';
  const a=program.indexOf(start),b=program.indexOf(stop);
  if(a<0||b<=a||program.indexOf(start,a+1)>=0||program.indexOf(stop,b+1)>=0)throw Error('origin');
  return program.slice(0,a)+core(d)+'\n'+program.slice(b);
}
// Tiny independent evaluator for this exact subset. No dynamic code execution.
function parse(code){
  const init='zero unit rnd lplace led t0xnb t0xob a0 t0aclip t1aclip t2aclip t3aclip t4aclip flag0 flag1 flag2'.split(' ');
  const vars=new Set(init);
  const body=code.split('\n').map(line=>{
    const [lhs,body]=line.trim().split(' = '),[n,t]=lhs.split(':');
    if(vars.has(n))throw Error('duplicate');
    const c=body.startsWith('const ')?Number(body.slice(6)):null;
    const fn=c===null?body.split('(')[0]:'const',args=c===null?body.split('(')[1].slice(0,-1).split(','):[];
    if(args.some(x=>!vars.has(x)))throw Error('unbound');
    if((fn.startsWith('compare.')?'bool':'i64')!==t)throw Error('type');
    vars.add(n);
    return env=>{
      const a=env[args[0]],b=env[args[1]];
      switch(fn){
        case 'const':env[n]=c;break;
        case 'int.mul.checked':env[n]=a*b;break;
        case 'int.add.checked':env[n]=a+b;break;
        case 'int.div.checked':env[n]=Math.trunc(a/b);break;
        case 'compare.gt':env[n]=a>b;break;
        case 'compare.lt':env[n]=a<b;break;
        case 'select':env[n]=a?b:env[args[2]];break;
        default:throw Error('unknown');
      }
      if(t==='i64'&&!Number.isSafeInteger(env[n]))throw Error('range');
    };
  });
  return (v,k,a,A)=>{
    const e={zero:0,unit:255,rnd:127,lplace:2**(10*k+9),led:Boolean(v),t0xnb:166,t0xob:196,a0:a,
      flag0:k===0,flag1:k===1,flag2:k===2};
    A.forEach((x,t)=>e['t'+t+'aclip']=x);
    body.forEach(row=>row(e));
    return Number(e.Pactive);
  };
}
function check(bank,front,program,hash){
  const rows=[];
  for(const {d,bits,rows:proof} of front.frontier){
    const code=core(d),run=parse(code);
    let n=0;
    for(const {k,lo} of proof)for(let v=0;v<2;v++)for(let q=0;q<2;q++)for(let a=lo;a<=255;a++)for(let mask=0;mask<32;mask++){
      let p=a,A=[];
      for(let t=0;t<5;t++){
        const [,,,x,y]=(t===0&&v?bank.pulse:bank.cold)[Number(q&&k===t)];
        p=Math.min(255,Math.max(0,Math.floor((x*p+127)/255)+y+((mask>>t)&1?d:-d)));
        A.push(p);
      }
      if(run(v,k,a,A)!==q)throw Error('different output');n++;
    }
    rows.push({d,bits,instructions:code.split('\n').length,checks:n,core:hash(code),program:hash(patch(program,d))});
  }
  return rows;
}
if(typeof module!=='undefined'&&require.main===module){
  const fs=require('node:fs'),hash=s=>require('node:crypto').createHash('sha256').update(s).digest('hex');
  const [bank,front,origin]=process.argv.slice(2,5).map(x=>fs.readFileSync(x,'utf8'));
  if(hash(bank)!=='73c35fb6a7ac1b566820e04e4a52e4b57f55552d1cf7d90b02e147e51d07c949'||
     hash(origin)!=='617f00ab2369067ea302a609510c1e3674610da632d9bfc27fcff065268f5d5e'||
     hash(front)!=='c43b0506ae6338a6ba9e6bdf217b2d628c75072edfbcc3e75160ec2a328fa9db')throw Error('input');
  console.log(JSON.stringify(check(JSON.parse(bank),JSON.parse(front),origin,hash)));
  if(process.argv.length===7)fs.writeFileSync(process.argv[6],patch(origin,Number(process.argv[5])),{flag:'wx'});
}
