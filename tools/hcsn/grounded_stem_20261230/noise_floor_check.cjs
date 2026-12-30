"use strict"
function audit(data){
  const names=["baseline","quorum","crop","wiener","both"]
  const modes=["clean","rumble","fan","band","burst","drift"]
  function guard(x,k){if(!x)throw Error(k)}
  const fields=["hits","wrong","lost","aliases","new_aliases","other_digits","denial",
    "unrelated","extra","nonspeech","qualified"]
  const blank=()=>Object.fromEntries(fields.map(k=>[k,0]))
  const panel=()=>Object.fromEntries(names.map(k=>[k,blank()]))
  const shape=x=>Object.keys(x).sort().join(",")
  const total=panel(), groups=Object.fromEntries(modes.map(q=>[q,panel()]))
  let i=0
  guard(data.targets===42&&data.nontargets===840&&data.groups.length===21,"denominator")
  guard(data.primary==="wiener"&&data.source==="rms"&&data.release===false,"identity")
  for(const mode of modes)for(let rep=0;rep<(mode==="clean"?1:4);rep++){
    const g=data.groups[i++],old=g.results.baseline
    guard(g.mode===mode&&g.rep===rep&&/^[0-9a-f]{64}$/.test(g.sha256),"schedule")
    guard(shape(g.results)===shape(total),"methods")
    for(const k of names){
      const s=g.results[k]
      guard(shape(s)===shape(blank())&&fields.every(t=>Number.isInteger(s[t])&&s[t]>=0),"row")
      guard(s.hits+s.wrong<=2&&s.lost<=old.hits&&s.hits>=old.hits-s.lost,"target")
      guard(s.qualified===Number(s.hits===2&&!s.aliases),"strict")
      guard(s.aliases===s.other_digits+s.denial+s.unrelated+s.extra+s.nonspeech,"alias sum")
      guard(s.other_digits<=8&&s.denial<=8&&s.unrelated<=8&&s.extra<=12&&s.nonspeech<=4,"breakdown")
      guard(s.aliases>=s.new_aliases&&s.aliases-s.new_aliases<=old.aliases&&s.new_aliases<=40-old.aliases,"old")
      for(let key of fields){
        groups[mode][k][key]+=s[key]
        total[k][key]+=s[key]
      }
    }
    guard(!old.lost&&!old.new_aliases&&!g.results.quorum.new_aliases,"base")
    for(const h of ["crop","wiener","both"])guard(g.results[h].lost===g.results.quorum.lost,"shared old decisions")
    guard(g.results.both.hits<=Math.min(g.results.crop.hits,g.results.wiener.hits),"intersection")
    guard(g.results.both.new_aliases<=Math.min(g.results.crop.new_aliases,g.results.wiener.new_aliases),"intersection")
  }
  for(let n of names)for(let f of fields)guard(total[n][f]===data.totals[n][f],"total")
  const w=total.wiener
  const pass=!w.aliases&&!w.wrong&&!w.lost&&w.hits>Math.max(total.quorum.hits,total.baseline.hits)
  guard(pass===data.meets_batch_rule,"decision")
  return {pass,total,groups}
}
if(typeof module!=="undefined"){
  module.exports=audit
  if(require.main===module)console.log(JSON.stringify(audit(require("./noise_floor_first.json"))))
}
