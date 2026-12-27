import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"

function verify(raw) {
  const must=b=>{if(!b) throw Error("attainment")}
  function rat(n,d=1n) {
    must(d>0n)
    let a=n<0n?-n:n,b=d
    while(b) [a,b]=[b,a%b]
    return [n/a,d/a]
  }
  const f=x=>{
    const [n,d=1n]=x.exact.split("/").map(BigInt)
    return rat(n,d)
  }
  const sub=([a,b],[c,d])=>rat(a*d-b*c,b*d)
  const add=([a,b],[c,d])=>rat(a*d+b*c,b*d)
  const mul=([a,b],[c,d])=>rat(a*c,b*d)
  const same=(x,y)=>must(sub(x,y)[0]===0n)
  const string=([a,b])=>String(a)+(b===1n?"":"/"+b)
  const one=rat(1n), tail=rat(1n,20n)
  const delta=f(raw.robust_minimum_own_parent_J_improvement.lower)
  must(raw.completed && raw.root_actions.join()==="4,5" && raw.primitive_classes===507)
  must(raw.new_Actor_represent===0 && raw.new_LP_MILP_valueDP===0)
  same(delta,f(raw.robust_minimum_own_parent_J_improvement.upper))
  let errors=[]
  for (const name of ["independent","learned"]) {
    const row=raw.laws[name]
    const p=row.parent, c=row.common_policy
    must(row.all_four_constraints && row.old_job.kappa==="1/4" && row.old_job.call_cost==="1/100")
    for (const v of [c,p]) {
      const value=sub(sub(f(v.mean),mul(f(v.CVaR95),rat(1n,4n))),mul(f(v.calls),rat(1n,100n)))
      same(value,f(v.J))
      same(f(v.completion),one)
    }
    same(f(c.calls),one)
    same(f(c.CVaR95),one)
    const error=mul(sub(one,f(c.mean)),rat(1n,2n))
    must(sub(error,tail)[0]>0n && sub(one,error)[0]>=0n)
    errors.push(error)
    same(sub(f(c.J),f(p.J)),delta)
    same(sub(f(c.mean),f(p.mean)),rat(6305039478318695n,144115188075855872n))
    same(f(p.calls),rat(11n,2n))
    same(f(p.CVaR95),rat(75660473739824333n,72057594037927936n))
    if(name==="independent") same(f(row.inherited_absolute_J_upper),f(c.J))
  }
  const a=raw.laws.learned
  const gap=sub(f(a.inherited_absolute_J_upper),f(a.common_policy.J))
  must(gap[0]>0n && sub(gap,rat(111n,1000000n))[0]<0n)
  const diff=sub(f(raw.laws.independent.parent.J),f(a.parent.J))
  must(diff[0]>0n)
  return {actions:raw.root_actions,root_errors:errors.map(string),minimax_relative:string(delta),
          absolute_interval:[string(f(a.common_policy.J)),string(f(a.inherited_absolute_J_upper))],
          inherited_absolute_gap:string(gap),independent_minus_learned:string(diff),
          fresh_tasks:0,repriced:false,scope:"mixture of complete episode laws"}
}
const blob=readFileSync(process.argv[2])
const idx=JSON.parse(readFileSync(new URL("main_episode_index.json",import.meta.url)))
const key="research/wsp_continuation_20261226_29b5/common_policy_attainment/attainment/RESULT.public.json"
const expected=idx.changed[key]
const id=createHash("sha1").update("blob "+blob.length+"\0").update(blob).digest("hex")
if(blob.length!==expected.bytes||id!==expected.blob) throw Error("input")
process.stdout.write(JSON.stringify(verify(JSON.parse(blob)),null,2)+"\n")
