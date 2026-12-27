import {readFileSync} from "node:fs"
import {join} from "node:path"

// Integer loss grid. Four units = one loss. Zero-probability atoms are retained.
function auditTerminal(load) {
  function ensure(v) { if (!v) throw Error("terminal invariant") }
  function ratio(x) {
    const [a,b="1"] = x.split("/")
    ensure(BigInt(b)>0n)
    return [BigInt(a),BigInt(b)]
  }
  const read=name=>JSON.parse(load(name+".public.json"))
  const source=read("tail_protection_development/zero_fee_development_v1/RESULT")
  ensure(source.completed && source.eta==="1" && source.fee_cap==="0" &&
         source.root_only_scope_derived_from_fee_upper && !source.population_qualification)
  const events=new Map(source.events.map(x=>[x.key.join("/"),x.count]))
  const reports=source.empirical_summaries
  const key=v=>v.cohort+"/"+v.law
  const lookup=new Map(reports.map(x=>[x.proposal+"/"+key(x),x]))
  ensure(lookup.size===24 && source.shared_parent_tail_rows.length===6)
  for (const v of source.shared_parent_tail_rows) {
    const [p,q]=ratio(v.strict_empirical_tail_lower)
    ensure(20n*p>q && v.empirical_mixture_risk_equal_by_theorem && !v.population_tail_condition_verified)
  }
  const shifts=[]
  let flipped=0
  for (const p of ["b17","ball_direct","ball_adam","full_mlp_adam"]) {
    const edits=events.get("ood/"+p+"/side_change_worlds")
    ensure(events.get("iid/"+p+"/side_change_worlds")===0)
    ensure(events.get("ood/"+p+"/parent_initial_submit")===372 &&
           events.get("iid/"+p+"/parent_initial_submit")===18)
    for (const law of ["learned","independent"]) {
      const [a,b,c]=["iid","ood","pooled"].map(x=>lookup.get(p+"/"+x+"/"+law))
      for (const row of [a,b,c]) {
        ensure(row.calls_reduction_exact==="0" && row.J_gain_exact===row.mean_gain &&
               row.empirical_risk_equality_proved && row.risk_reduction_exact_if_empirical_tail_condition==="0")
        ensure(row.positive_worlds+row.negative_worlds+row.zero_worlds===row.old_worlds)
      }
      ensure(a.zero_worlds===512 && a.mean_gain==="0" && b.old_worlds===512 && c.old_worlds===1024)
      ensure(b.positive_worlds+b.negative_worlds===edits && b.zero_worlds+512===c.zero_worlds)
      const [s,t]=ratio(b.mean_gain),[u,v]=ratio(c.mean_gain)
      ensure(s*v===2n*u*t && (s<0n)===(p==="b17") && s!==0n)
      // Probability moved from loss +1 to -1, exact signed fraction.
      shifts.push({p,law,edited:edits,positive:b.positive_worlds,negative:b.negative_worlds,
                   ood_mass:s+"/"+(2n*t),pooled_mass:u+"/"+(2n*v),dominance:s>0n?"child":"parent"})
      flipped+=edits
    }
  }
  ensure(flipped===90 && source.counts.exact_root_payoff_sign_transforms===flipped &&
         source.counts.exact_parent_PMF_reuses+flipped===source.unchanged_full_calls_distributions)
  const state=read("whole_world_calibration/train0000_mechanics_v1/RESULT")
  const counts=state.independent_counts
  ensure(counts.state_actions===counts.continuation_actions+counts.terminal_actions &&
         counts.state_actions===2195 && counts.augmented_states===569 && counts.physical_states===554)
  ensure(state.incomplete_cap_run_retained_at_score_one && state.completed)
  const checks=[]
  function grid(fees) {
    const points=[...new Set([-4,4,8,...fees.flatMap(f=>[f-4,f+4])])].sort((a,b)=>a-b)
    const narrow=fees.at(-1)-fees[0]<=8
    const stats={fees,tests:0,dominant:0,mean_up_tail_worse:0,mean_up_no_dominance:0,
                 prefix_suffix_false_positive:0,atom_exact:0}
    function evaluate(good,common) {
      const hist=new Map(points.map(v=>[v,0]))
      const n=common[0],top=common[1],tie=common[2]
      hist.set(-4,n-3*fees.length-top-tie)
      hist.set(8,top)
      hist.set(4,tie)
      for(const [i,f] of fees.entries()){
        hist.set(f-4,hist.get(f-4)+good[i])
        hist.set(f+4,hist.get(f+4)+3-good[i])
      }
      let left=n,tail=0,mean=0,cdf=[],count=0
      for(const v of points) {
        mean+=v*hist.get(v)
        count+=hist.get(v)
        cdf.push(count)
      }
      for(let j=points.length-1;j>=0;j--) {
        const k=points[j],filled=Math.min(left,20*hist.get(k))
        tail+=k*filled
        left-=filled
      }
      ensure(count===n && left===0)
      return {tail,mean,cdf,upper:n-cdf[points.indexOf(4)-1]}
    }
    for (const common of [[100,0,0],[101,4,0],[100,0,5],[101,6,0]]) {
      const states=Array.from({length:4**fees.length},(_,k)=>{
        const v=fees.map((_,i)=>(k>>>(2*i))&3)
        return {v,...evaluate(v,common)}
      })
      for(const a of states) for(const b of states) {
        const d=b.v.map((x,i)=>x-a.v[i])
        const s=d.reduce((x,y)=>x+y)
        ensure(a.mean-b.mean===8*s)
        const increments=points.map((z,j)=>b.cdf[j]-a.cdf[j])
        for(const [j,z] of points.entries()) {
          let mass=0
          for(const [i,f] of fees.entries()) if(z-4<f && f<=z+4) mass+=d[i]
          ensure(mass===increments[j])
        }
        const dominates=increments.every(v=>v>=0)
        let prefix=0,oneSided=true
        for(const x of d) {
          if(prefix<0 || prefix>s) oneSided=false
          prefix+=x
        }
        oneSided=oneSided && s>=0
        if(narrow) ensure(dominates===oneSided)
        if(dominates) ensure(s>=0 && b.tail<=a.tail)
        if(fees.length===1) {
          ensure(dominates===(s>=0))
          const equality=s===0 || Math.min(a.upper,b.upper)*20>=common[0]
          ensure((a.tail===b.tail)===equality)
          if(s!==0 && common[1]*20<common[0] && equality) stats.atom_exact++
        }
        stats.tests++
        stats.dominant+=+dominates
        stats.mean_up_tail_worse+=+(s>0 && b.tail>a.tail)
        stats.mean_up_no_dominance+=+(s>0 && !dominates)
        stats.prefix_suffix_false_positive+=+(oneSided&&!dominates)
      }
    }
    checks.push(stats)
  }
  for(const fees of [[0],[0,2],[0,1,2],[0,4,8],[0,1,8,9],[0,12,24]]) grid(fees)
  ensure(checks[0].atom_exact>0 && checks[1].mean_up_tail_worse>0 && checks.at(-1).prefix_suffix_false_positive>0)
  return {fixed_manifest:"dae7d4d28e332fc0e6d1569a2b64e87ef4c3e958",shifts,checks,
          tests:checks.reduce((x,t)=>x+t.tests,0),new_worlds:0,population_test:false}
}

const table=auditTerminal(path=>readFileSync(join(process.argv[2],path),"utf8"))
process.stdout.write(JSON.stringify(table,null,2)+"\n")
