function checkR1ResidualPrimitive(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
need(I.pinText(input.source).git_blob==="8c9bb85bed6b3d75958f12baaa44781765dc377f","fixed byte-anchor source");
need(I.pinText(input.original).git_blob==="2be8759629d71968068dab975ae034ed01e9678c","fixed qualified native-coordinate reference");
need(I.pinText(input.anchor).git_blob==="8fb6bb0d5686fe0d8a50374078181fe9dff24b79","complete prior exact identity certificate");
need(I.pinText(input.raw).git_blob==="4946c4e75e1610fa5ba10e2afbb22fcb1a36cced","complete independently decoded original raw quality record");
need(I.pinText(input.math).git_blob==="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f","unchanged qualified rational primitives");
need(input.source.includes("type(raw) is bytes and 0 <= len(raw) <= codec.PAYLOAD_CAP and (mode == 0 or len(raw) > 0)"),"exact canonical empty-text/native-nonempty anchor predicate");
for(const [mode,n,expected] of [[0,0,true],[0,63,true],[0,-1,false],[1,0,false],[2,0,false],[3,0,false]])need((Number.isInteger(n)&&0<=n&&n<=32768&&(mode===0||n>0))===expected,"explicit anchor byte boundary");
const old="\nreturn {need,same,digest,pin,R,F,P,add,sub,mul,div,cmp,eq,point,IDS,L,ARMS,SCALES,PER,compact,assess,verifyAudit,rounded32,";
const added=old.replace("return {","return {sum,Z,O,");
need(input.math.split(old).length===2,"unique terminal export");const expanded=input.math.replace(old,added);
need(expanded.replace(added,old)===input.math,"exact math bodies unchanged");
const E=eval("("+expanded+")")(I),{R,F,P,add,sub,mul,div,cmp,eq,sum,Z,O,rounded32,same}=E;
function body(s,a,b){const x=s.indexOf(a),y=s.indexOf(b,x);need(x>=0&&y>x,"unique source section");return s.slice(x,y).trim();}
need(body(input.source,"def round_even_ratio(","\ndef emit_native_coordinates(")===
 body(input.original,"def round_even_ratio(","\ndef native_coordinates("),"same signed ties-even integer serializer primitive");
need(body(input.source,"def emit_native_coordinates(","\ndef damaged_coordinate(")===
 body(input.original,"def emit_native_coordinates(","\n@torch.no_grad()"),"same complete native PCM/RGB serializer function");
need(input.source.includes('BETAS = (F(0), F(1, 64), F(1, 32), F(1, 16), F(1, 8))')&&
 input.source.includes('TASK_KIND = "restoration_epic16_known_damage_v1"'),"fixed independent restoration-only gates");
const zero=body(input.source,"    if beta == 0:","    need(type(head_words)");
need(zero.includes('head_words is None')&&zero.includes('"raw": raw, "decoded": decoded')&&
 zero.includes('"primitive_emit_calls": 0, "primitive_decode_calls": 0')&&
 !zero.includes("emit_native_coordinates(")&&!zero.includes("codec.decode("),"zero gate keeps exact input objects and bypasses codec/head input");
const u32=a=>a>>>0;
function floatOf(word){const b=new ArrayBuffer(4),d=new DataView(b);d.setUint32(0,word,true);return d.getFloat32(0,true);}
function exactDouble(x){
 need(Number.isFinite(x),"finite reference scalar");const b=new ArrayBuffer(8),d=new DataView(b);d.setFloat64(0,x,true);
 const bits=d.getBigUint64(0,true),negative=bits>>63n,e=Number((bits>>52n)&2047n),m=bits&((1n<<52n)-1n);
 let n=e?m+(1n<<52n):m;if(negative)n=-n;const power=e?e-1075:-1074;
 return power>=0?R(n<<BigInt(power)):R(n,1n<<BigInt(-power));
}
function roundAbsolute(n,d){
 const sign=n<0n?-1n:1n,a=n<0n?-n:n,q=a/d,r=a%d;
 return sign*(q+(2n*r>d||2n*r===d&&(q&1n)?1n:0n));
}
function roundFloor(n,d){
 let q=n/d,r=n%d;if(r<0n){q--;r+=d;}return q+(2n*r>d||2n*r===d&&(q%2n!==0n)?1n:0n);
}
function coordinate(mode,current,word,gateShift,selected=true){
 const magnitude=word&0x7fffffff;
 if(magnitude>0x3f800000)throw Error("head word outside finite unit interval");
 if(!selected)return BigInt(current);
 const exponent=(magnitude>>>23)&255,mantissa=BigInt((magnitude&0x7fffff)|(exponent?0x800000:0));
 let power=exponent?exponent-150:-149,n=word>>>31?-mantissa:mantissa;
 if(mode===2)power+=15-gateShift;else{n*=255n;power-=1+gateShift;}
 let d=1n;if(power>=0)n<<=BigInt(power);else d<<=BigInt(-power);
 let out=roundFloor(BigInt(current)*d+n,d),lo=mode===2?-32768n:0n,hi=mode===2?32767n:255n;
 return out<lo?lo:out>hi?hi:out;
}
const positive=[0,1,0x007fffff,0x00800000,0x33800000,0x3e800000,0x3effffff,0x3f000000,0x3f000001,0x3f7fffff,0x3f800000];
const words=[...positive,...positive.map(x=>u32(x+0x80000000))];
let coordinateCases=0;
for(const mode of [1,2,3])for(const current of mode===2?[-32768,-32767,-1,0,1,32766,32767]:[0,1,127,128,254,255])
 for(const shift of [6,5,4,3])for(const word of words){
  const f=exactDouble(floatOf(word)),scale=mode===2?R(32768):R(255,2),x=add(R(current),mul(mul(f,scale),R(1,1n<<BigInt(shift))));
  const ideal=roundAbsolute(x[0],x[1]),lo=mode===2?-32768n:0n,hi=mode===2?32767n:255n,want=ideal<lo?lo:ideal>hi?hi:ideal;
  need(coordinate(mode,current,word,shift)===want,"independent exact F64-value versus integer-F32 coordinate "+coordinateCases);
  need(coordinate(mode,current,word,shift,false)===BigInt(current),"protected coordinates remain exactly unchanged");
  coordinateCases++;
 }
let rejected=0;for(const word of [0x3f800001,0xbf800001,0x7f800000,0xff800000,0x7fc00000,0xffc12345]){
 let error=null;try{coordinate(1,128,u32(word),6);}catch(e){error=e.message;}need(error!==null,"invalid whole numeric head word rejected");rejected++;
}
let ties=0;for(let k=-32770;k<=32770;k++){
 need(roundFloor(2n*BigInt(k)+1n,2n)===roundAbsolute(2n*BigInt(k)+1n,2n),"signed half-integer tie "+k);ties++;
}
const length={1:3072,2:16000,3:12288},counts={};
for(const mode of [1,2,3]){
 let n=0;for(let index=0;index<length[mode];index++){
  const pixel=Math.floor(index/3),sel=mode===1?(pixel%32>=8&&pixel%32<24&&Math.floor(pixel/32)>=8&&Math.floor(pixel/32)<24):
   mode===2?(index>=4000&&index<12000):(index>=3072&&index<9216);
  n+=Number(sel);
 }counts[mode]=n;
}
need(same(counts,{1:768,2:8000,3:6144}),"whole fixed known corruption support cardinalities");
need(cmp(R(255,512),R(1,2))<0,"separate beta1/256 RGB all-head rounding-flat lemma; not a registered candidate");
const anchor=JSON.parse(input.anchor),raw=JSON.parse(input.raw),rawMap=new Map(raw.rows.map(x=>[x.video_id,x]));
need(anchor.identity_anchor.rows.length===16&&raw.rows.length===16,"all prior actual restoration contexts");
let domains=0,min=null;
for(const row of anchor.identity_anchor.rows){
 const decoded=rawMap.get(row.video_id);need(decoded&&decoded.split===row.split&&
 same(row.raw_qualities,decoded.qualities.map(x=>x.exact)),"identity anchor uses the actual independently decoded qualities");
 const q=row.raw_qualities.map(F),joint=add(div(sum(q),R(8)),div(q.reduce((a,b)=>cmp(a,b)<=0?a:b),R(2)));
 need(eq(joint,F(row.raw_joint_quality))&&eq(joint,F(decoded.joint_quality_exact)),"exact actual raw joint quality");
 need(row.identity_reward_domains.length===9,"all price/depth domains");
 for(const r of row.identity_reward_domains){
  const scale=F(r.scale),fee=mul(R([10,25,39][r.depth],64),scale),reward=sub(joint,fee),phi=rounded32(reward);
  need(eq(fee,F(r.fee))&&eq(reward,F(r.reward))&&eq(phi,F(r.Q32))&&cmp(reward,Z)>=0&&cmp(reward,O)<=0&&cmp(phi,Z)>=0&&cmp(phi,O)<=0,
   "complete actual-data identity reward/Q32 domain "+domains);
  if(min===null||cmp(reward,min.reward)<0)min={video_id:row.video_id,split:row.split,scale:r.scale,depth:r.depth,reward,phi};domains++;
 }
}
need(same(P(min.reward),["29073915169506197","290262211430400000"])&&min.video_id==="P22_105"&&
 same(P(min.phi),["430202451","4294967296"]),"same positive strict actual-data identity minimum");
return{schema:"hepta.r1.byte-anchor-residual.source-proof-check.v1",status:"SOURCE_ARITHMETIC_AND_ACTUAL_DATA_ANCHOR_CONDITIONS_PASS",
 input_pins:Object.fromEntries(Object.entries(input).map(([k,s])=>[k,I.pinText(s)])),checks,
 native_coordinate_cases:coordinateCases,signed_half_integer_ties:ties,invalid_head_words_rejected:rejected,support_counts:counts,
 actual_prior_quality_rows:16,identity_price_depth_domains:domains,
 minimum_identity_reward:{...min,reward:P(min.reward),phi:P(min.phi)},
 scalar_reference:"Exact binary64 representation of the decoded F32 value and independent absolute signed ties-even; no neural execution.",
 copied_native_round_and_serializer_functions_byte_identical:true,
 conditional_feasibility:"At beta0, both epochs preserve each original complete payload bytes; consequently all96 expected quality floors are equalities and all listed actual-data domains hold. Checkpoint/control/runtime and new scientific source admission remain separate.",
 not_proven:["a positive-beta quality or utility gain","numeric-head training at beta0","shared neural realizability of arbitrary coordinate fixtures","first generation or missing-modality feasibility","Python compilation or native codec execution of this new source","global F32 backend error bridge"],
 H_calls:0,new_model_calls:0,Python_calls:0,refs_changed:0};
}
