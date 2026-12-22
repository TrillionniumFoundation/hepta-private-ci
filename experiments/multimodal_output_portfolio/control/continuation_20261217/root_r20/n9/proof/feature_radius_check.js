function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}
function verifyActualOriginBoxes(c,t){
 const{F,add,sub,mul,square,le,sum,pair,value,words}=rationalTools();
 let checks=0;function need(v,m){checks++;if(!v)throw Error(m);}
 const raw=words(c.origin_policy_f32_hex).exact;
 const rows=Array.from({length:5},(_,a)=>raw.slice(22*a,22*a+22).concat([raw[110+a]]));
 const B=F(...c.remaining_policy_ball_squared),r2=F(49,625);
 let maxMapped=F(0),minOther=null,maxOther=null,minStop=null,maxStop=null,countOne=0;
 need(c.nodes.length===72&&t.cells.length===72,"all72 actual nodes");
 for(let n=0;n<72;n++){
  const x=words(c.nodes[n].features_23_f32_hex).exact;
  need(x.length===23,"whole original features");
  const mapped=mul(B,sum(x.map(square)));
  need(le(mapped,r2),"original shared policy sphere maps inside z-radius7/25");
  if(le(maxMapped,mapped))maxMapped=mapped;
  for(let a=0;a<5;a++){
   const z=sum(rows[a].map((v,j)=>mul(v,x[j])));
   if(a<4){
    need(le(F(-7,1000),z)&&le(z,F(-1,200)),"nonstop origin preactivation box");
    if(minOther===null||le(z,minOther))minOther=z;
    if(maxOther===null||le(maxOther,z))maxOther=z;
   }else{
    need(le(F(1023,1000),z)&&le(z,F(513,500)),"stop origin preactivation box");
    if(minStop===null||le(z,minStop))minStop=z;
    if(maxStop===null||le(maxStop,z))maxStop=z;
   }
  }
  const donor=n%9===0?3:1;
  if(t.cells[n].counts[donor]===1)countOne++;
 }
 need(countOne===56,"56 fixed J donor count1 cells");
 return {schema:"N9.independent-actual-origin-box-subllemma.v1",success:true,checks,
 maximum_B_X_squared:pair(maxMapped),maximum_B_X_squared_approx:value(maxMapped),
 nonStop_z_min:pair(minOther),nonStop_z_max:pair(maxOther),stop_z_min:pair(minStop),stop_z_max:pair(maxStop),
 preactivation_radius_bound:["7","25"],excluded_candidate_count1_requirements:countOne,
 inference_scope:"Exact actual inputs and polynomial geometry only; transcendental bounds independently pending.",
 actual_model_calls:0,solver_calls:0,global_infeasibility_claimed:false};
}
