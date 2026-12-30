/* TRAIN landing_train.json 8f8b79f48ebbc3ff42b5f2a0dfdbffdabbeb39aa88263a8496f6f379e6b22d01
部署前需锁原读出、修正臂与评分器。单步共用同一 board。原落点旧命令合法，若没有严格碰撞则原样返回，与 landing.project 相同，无需标签。只在碰撞时调用选中臂并复核输出。由此 clear 旧成功 A 必保留。拒改不能解释为安全。chain 仅否决 TRAIN 链成功数下降，不保证新链。
假设联合分布 (1−ε)p+εv，p 是 23385 条 TRAIN 等权，v 任意。ppm 为 ε 上界，各 fees 是均值增费上界，均以百万分之一计。两代各费用在 [0,1/32]，未知拒绝。令 F/B/A 为未命中、命中碰撞、命中无碰撞，取 −1,−.5,0。Φ=μ−.5(√(1+V)−1)，净增=(ΔΦ−增费)/2。
全域最坏新质量全投 B→F。型(o,n)梯度=h新(n)−h旧(o)，h(x)=x−(x²−2μx)/(4√(1+V)) 严增。旧非A时 B→F 最小，其梯度≤−.75+.5625<0，低于 A→A 的0。沿可行线段积分即证，故 ε 取上界。纯 joint 同时最坏，增量严格正才可选。stat 以两倍值的整矩外包根号，扣一末位取净增下界，取最大正下界。只选一个全局臂，逐行看得分再混选会改变统计对象。
反例允许新样本旧 A→F 会推翻上述门，故必须锁定 A。slide 虽胜160负73，纯 joint 仅容 ε<87/(23385+87)，且整链 16→15。以上是条件界，实际没有外部假设证据时返回 field。
*/
// Frozen TRAIN. PPM inputs are externally justified caps, not estimates from these rows.
const arms={tick:[12961,12653,16],local:[12965,12686,16],
 half:[13005,12903,16],nearest:[13018,13018,15],slide:[13048,13048,15]};
function root(x){
 let a=1n;
 while(a*a<=x)a*=2n;
 for(let t=a/2n;t;t/=2n)if((a-t)**2n>x)a-=t;
 return a-1n
}
function select(ppm,fees={},chain=true){
 let pick='field',best=0n;
 const n=23385n,d=1000000n,s=1n<<48n,h=4n*n*d*s;
 if(!Number.isInteger(ppm)||ppm<0||ppm>1e6)return {pick};
 const k=BigInt(ppm);
 function stat(j,c,i){
  j=BigInt(j);c=BigInt(c);
  let a=(-2n*n+j+c)*(d-k)+n*i*k,b=(4n*n-3n*j-c)*(d-k)+n*i*i*k;
  return [a,root((4n*(n*d)**2n+n*d*b-a*a)*s*s)]
 }
 let [o,z]=stat(12961,12638,-1n);
 for(const [name,[j,c,steps]] of Object.entries(arms)){
  let fee=fees?.[name];
  if(!Number.isInteger(fee)||fee<0||fee>31250||chain&&steps<16)continue;
  if(BigInt(j-12961)*(d-k)<=n*k)continue;
  let [m,v]=stat(j,c,-2n),l=2n*(m-o)*s+z-v-1n-4n*n*BigInt(fee)*s;
  if(l>best){best=l;pick=name}
 }
 return {pick,netLower:[String(best),String(2n*h)]}
}
function test(){
 const fees={tick:0,local:0,half:0,nearest:0,slide:0};
 for(let [e,f,c,w]of [[0,{},true,'field'],[0,fees,true,'half'],
 [1878,fees,true,'half'],[1879,fees,true,'field'],[3706,fees,false,'slide'],
 [3707,fees,false,'field'],[171,{local:0},true,'local'],[172,{local:0},true,'field'],
 [0,{half:6227},true,'half'],[0,{half:6228},true,'field']])
  if(select(e,f,c).pick!==w)throw Error('failed '+e)
}
test();
function verify(table) {
 if(table.split!=='train')throw Error('split')
 const actual={},diffs={},scale=1000000
 for(const [name,row] of Object.entries(table.summary)){
  const {chain,rows}=row
  const vals=name==='field'?[12961,12638,16]:arms[name]
  if(!vals || rows.n!==23385 || rows.joint!==vals[0] || rows.clear!==vals[1] ||
     chain.all_steps!==vals[2] || chain.final_all!==vals[2]) throw Error('input mismatch')
  actual[name]=[rows.joint,rows.clear,chain.all_steps,chain.final_all]
 }
 if(Object.keys(actual).length!==6)throw Error('missing input')
 function score(name,eps,failure) {
  const [j,c]=actual[name],q=1-eps
  const y=q*(c/23385),mid=q*((j-c)/23385)
  const M=y*0-.5*mid-q*(1-j/23385)+eps*failure
  const V=.25*mid+q*(1-j/23385)+eps*failure*failure-M*M
  return M-.5*(Math.sqrt(1+V)-1)
 }
 let checks=0,worst=0
 for(let name of Object.keys(arms)){
  let max=-1, protectedMax=-1
  for(let k=0;k<=3707;k++) {
   const {pick,netLower}=select(k,{[name]:0},false)
   const eps=k/scale
   const gain=(score(name,eps,-1)-score('field',eps,-.5))/2
   const admissible=gain>0 && (actual[name][0]-12961)*(scale-k)>23385*k
   if((pick===name)!==admissible)throw Error('criterion')
   if(admissible) {
    const bound=Number(netLower[0])/Number(netLower[1])
    worst=Math.max(worst,Math.abs(gain-bound))
    if(Math.abs(gain-bound)>2e-14)throw Error('bound')
    max=k
   }
   const protectedPick=select(k,{[name]:0},true).pick
   if((protectedPick===name)!==(admissible && actual[name][2]===16))throw Error('chain')
   if(protectedPick===name)protectedMax=k
   checks++
  }
  diffs[name]={free_max_ppm:max,chain_max_ppm:protectedMax}
 }
 const gate=select(1800,{half:4900})
 const e=.0018
 const ifUnprotected=(score('half',e,-1)-score('field',e,0)-.0049)/2
 if(gate.pick!=='half'||ifUnprotected>=0||select(undefined,{half:0}).pick!=='field'||select(0).pick!=='field')throw Error('reversal')
 for(let j=0n;j<=10000n;j++){
  for(let x of [j,j*j, j*(2n**54n)+j*j, (2n**115n)+j]){
    const y=root(x)
    if(y*y>x || (y+1n)*(y+1n)<=x)throw Error('sqrt')
  }
 }
 return {schema:'landing.conditional.1',actual,diffs,comparisons:checks*2,sqrt_checks:40004,
         max_absolute_gap:worst,reversal:{guarded:gate,unprotected_float:ifUnprotected},default_pick:select().pick}
}
const fs=require('node:fs'),crypto=require('node:crypto')
const data=fs.readFileSync(__dirname+'/landing_train.json')
if(crypto.createHash('sha256').update(data).digest('hex')!=='8f8b79f48ebbc3ff42b5f2a0dfdbffdabbeb39aa88263a8496f6f379e6b22d01')throw Error('TRAIN')
console.log(JSON.stringify(verify(JSON.parse(data.toString('utf8'))),null,1))
