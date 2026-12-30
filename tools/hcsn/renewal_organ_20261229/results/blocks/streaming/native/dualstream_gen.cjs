// Deterministic generator for HIA v9. No input tables or unfrozen weights.
function source(){
 const L=['hia-asm.v2 hepta.hia.program.v9 dualstream',
   'fn streamframe(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(entry)',
   'block entry(*)'];
 function emit(s){L.push('  '+s)}
 function value(n,t,x){emit(n+':'+t+' = '+x);return n}
 function C(n,q,t='i64'){return value(n,t,'const '+q)}
 function M(n,op,a,b,t='i64'){return value(n,t,'int.'+op+'.checked('+a+','+b+')')}
 function cmp(n,op,x,y){return value(n,'bool','compare.'+op+'('+x+','+y+')')}
 function sel(n,c,x,y){return value(n,'i64','select('+[c,x,y].join(',')+')')}
 function off(n,x,d){return M(n,'add',x,C(n+'delta',d,'usize'),'usize')}
 function load(n,a,p){
   value(n+'bits','u64','buffer.load.u64.le('+a+','+p+')');
   return value(n,'i64','int.cast('+n+'bits) {"mode":"wrap"}')
 }
 function save(n,a,p,v){
   value(n,'u64','int.cast('+v+') {"mode":"wrap"}');
   emit('_ = buffer.store.u64.le('+a+','+p+','+n+')')
 }
 const common={a:'readbuf',o:'mutbuf',ed:'bool',idx:'usize',ri:'usize',ro:'usize',k:'i64'};
 function block(n,p,types){L.push('block '+n+'('+Object.keys(types).map(x=>p+x+':'+types[x]).join(',')+')')}
 C('ev',32,'usize');load('ver','a','ev');C('eone',1);cmp('mode','eq','ver','eone');
 C('wi',0,'usize');C('in0',40,'usize');C('out0',32,'usize');C('k0',0);
 emit('jump word(a,o,mode,wi,in0,out0,k0)');
 block('word','w',common);
 load('inputword','wa','widx');
 let threshold=C('tailth',67);
 for(let j=2;j>=0;j--){
   let c=cmp('inword'+j,'eq','wk',C('group'+j,j));
   threshold=sel('thr'+j,c,C('old'+j,[55,57,61][j]),threshold)
 }
 sel('threshold','wed',C('newth',58),threshold);
 C('bitone',1);C('sumzero',0);
 emit('jump lane(wa,wo,wed,widx,wri,wro,wk,threshold,inputword,bitone,sumzero)');
 block('lane','l',{...common,th:'i64',word:'i64',scale:'i64',sum:'i64'});
 C('zero',0);C('two',2);C('rnd',127);C('unit',255);
 C('tenbits',1024);
 M('rest','div','lword','two');M('even','mul','rest','two');M('lsb','sub','lword','even');
 cmp('pulse','gt','lsb','zero');
 let B=load('b0','la','lri'),A=load('a0','la',off('aptr','lri',8));
 const OLD=[[172,0,16,196,59],[172,14,49,116,46]],NEW=[[134,0,23,166,89],[134,16,73,70,62]];
 function saturate(tag,n,d){
   let v=M(tag+'noisy','add',n,d),a=cmp(tag+'low','lt',v,'zero'),b=cmp(tag+'high','gt',v,'unit');
   return sel(tag+'clip',a,'zero',sel(tag+'upper',b,'unit',v))
 }
 for(let t=0;t<5;t++){
   let T='t'+t;
   let here=cmp(T+'here','eq','lk',C(T+'index',t));
   let firing=value(T+'fire','bool','bool.and('+here+',pulse)');
   let [u,v,w,x,y]=['u','v','w','x','y'].map((s,j)=>{
     let p=T+s;
     let old=sel(p+'old',firing,C(p+'oa',OLD[1][j]),C(p+'ob',OLD[0][j]));
     if(t!==0)return old;
     let neu=sel(p+'new',firing,C(p+'na',NEW[1][j]),C(p+'nb',NEW[0][j]));
     return sel(p+'chosen','led',neu,old)
   });
   let bb=M(T+'ub','mul',B,u),ba=M(T+'va','mul',A,v),aa=M(T+'xa','mul',A,x);
   let d=M(T+'line','add',bb,ba);
   function next(s,r,bias,offset){
      let a=M(s+'plus','add',r,'rnd'),h=M(s+'scaled','div',a,'unit');
      let j=M(s+'shift','add',h,bias);
      return saturate(s,j,load(s+'noise','la',off(s+'ptr','lri',offset)))
   }
   B=next(T+'b',d,w,16+16*t);A=next(T+'a',aa,y,24+16*t);
 }
 save('bout','lo','lro',B);save('aout','lo',off('destA','lro',8),A);
 cmp('on','ge',B,'lth');sel('contrib','on','lscale','zero');M('packed','add','lsum','contrib');
 M('factor','mul','lscale','two');cmp('again','lt','factor','tenbits');
 off('nri','lri',96);off('nro','lro',16);
 emit('branch again lane(la,lo,led,lidx,nri,nro,lk,lth,rest,factor,packed) flush(la,lo,led,lidx,nri,nro,lk,packed)');
 block('flush','f',{...common,packed:'i64'});
 save('result','fo','fidx','fpacked');
 off('newidx','fidx',8);M('nextk','add','fk',C('stepk',1));cmp('more','lt','nextk',C('four',4));
 C('success',0,'u32');
 emit('branch more word(fa,fo,fed,newidx,fri,fro,nextk) done(success)');
 block('done','d',{status:'u32'});emit('ret(dstatus)');L.push('end');
 return L.join('\n')+'\n'
}
if(typeof module!=='undefined'&&typeof require!=='undefined'){
 module.exports=source;if(require.main===module)process.stdout.write(source())
}
