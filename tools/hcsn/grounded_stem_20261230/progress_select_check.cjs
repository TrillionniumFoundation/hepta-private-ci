"use strict"
// Check the published aggregate without touching utterances, or replay all
// frozen windows from a user-supplied directory of the five upstream TSVs.
const names=["airline","fastfood","finance","insurance","media"]
const paths=["rollback","root"]
function need(x,message){if(!x)throw Error(message)}
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
function better(a,b){
  return [0,1].every(i=>a[i].nll<b[i].nll&&a[i].brier<b[i].brier&&a[i].ece<=b[i].ece)
}
function losses(a,b){
  return [0,1].every(i=>a[i].nll<b[i].nll&&a[i].brier<b[i].brier)
}
function worse(a,b){
  return [0,1].some(i=>a[i].nll>b[i].nll||a[i].brier>b[i].brier)
}
function audit(all){
  need(same(Object.keys(all),names),"domains")
  const totals={}
  for(const path of paths){
    const count={windows:0,proposals:0,passes:0,reversals:0,noEdit:0,retentionFailures:0,
      fullPass:0,distinctPass:0,distinctReversals:0,lossWinsBothSets:0,halfQuality:0,
      candidateChecks:0,proposedDigitChanges:0,retainedDigitChanges:0,
      dialogs:0,duplicates:0,events:0,distinctEvents:0}
    const domains={}
    for(const name of names){
      const r=all[name],g=r.modes[path]
      need(r.samples===5120&&r.productionActions===0&&g.length===3,"coverage")
      need(same(r.modes.rollback[0],r.modes.root[0]),"shared start")
      need(r.qualifies===r.modes.rollback.every(t=>t.pass),"domain qualification")
      const rows=[]
      for(const [j,t] of g.entries()){
        const d=t.decision
        need(t.from===3584+512*j&&d.tested===765&&[2,1,0].includes(d.rate),"window")
        need(Number.isInteger(d.mask)&&d.mask>=0&&d.mask<=255,"mask")
        need(d.eligible>=0&&d.eligible<=d.tested&&Boolean(d.eligible)===Boolean(d.mask),"choice")
        if(d.mask)need(better(d.scores,d.before)&&d.gain>0,"internal")
        else need(d.changes===0&&same(d.scores,d.before)&&!t.pass,"no proposal")
        for(const z of [t.a,t.b]){
          for(const h of [0,1]){
            const y=z.current[h]
            need(y.n>0&&y.n===z.current[0].n,"events")
            for(const k of ["anchor","after","unconditional"]){
              const a=z[k][h]
              need(a.n===y.n&&a.yes===y.yes,"targets")
            }
          }
          need(z.gate===(better(z.after,z.current)&&better(z.after,z.anchor)),"quality")
          if(!d.mask)need(same(z.current,z.after),"no edit changed score")
        }
        need(t.pass===(t.a.gate&&t.b.gate&&t.retention),"joint gate")
        need(t.reversal===worse(t.a.after,t.a.current),"reversal")
        need(t.excluded>=0&&t.excluded<512&&t.b.current[0].n<=t.a.current[0].n,"dedup")
        if(!t.excluded)need(same(t.a,t.b),"unchanged set")
        const both=fn=>[t.a,t.b].every(z=>fn(z))
        count.windows++
        count.candidateChecks+=d.tested
        count.proposals+=Number(!!d.mask)
        count.noEdit+=Number(!d.mask)
        count.passes+=Number(t.pass)
        count.reversals+=Number(t.reversal)
        count.retentionFailures+=Number(!t.retention)
        count.fullPass+=Number(t.a.gate)
        count.distinctPass+=Number(t.b.gate)
        count.distinctReversals+=Number(worse(t.b.after,t.b.current))
        count.lossWinsBothSets+=Number(both(z=>losses(z.after,z.current)&&losses(z.after,z.anchor)))
        count.halfQuality+=Number(both(z=>better(z.unconditional,z.current)&&better(z.unconditional,z.anchor)))
        count.proposedDigitChanges+=d.changes
        count.retainedDigitChanges+=path==="root"||t.pass?d.changes:0
        count.dialogs+=512
        count.duplicates+=t.excluded
        count.events+=t.a.current[0].n
        count.distinctEvents+=t.b.current[0].n
        rows.push({mask:d.mask,rate:d.rate,eligible:d.eligible,excluded:t.excluded,
          full:t.a.gate,distinct:t.b.gate,reversal:t.reversal,distinctReversal:worse(t.b.after,t.b.current),
          pass:t.pass})
      }
      domains[name]=rows
    }
    totals[path]={count,domains}
  }
  const a=totals.rollback.count,b=totals.root.count
  for(const k of ["windows","dialogs","duplicates","events","distinctEvents"])
    need(a[k]===b[k],"same exposure")
  need(a.windows===15&&a.dialogs===7680,"denominator")
  return {qualifies:a.passes===15,productionActions:0,...totals}
}

function main(){
  const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto")
  const input=n=>fs.readFileSync(path.join(__dirname,n))
  const sha=b=>crypto.createHash("sha256").update(b).digest("hex")
  const lock=input("progress_select_frozen.sha256")
  need(sha(lock)==="9aed66a0703af83682c02573faf62b3b6a1428b9438810519429fa94ad73d675","manifest")
  for(const line of lock.toString("utf8").trim().split("\n")){
    const [digest,name]=line.split("  ")
    need(sha(input(name))===digest,"frozen file "+name)
  }
  const data=input("progress_select_first.json"),sources=input("dogo_sources.json")
  need(sha(sources)==="81a120b5d6ff9bec788f3209b41297e9095b2fc1ab78742fadd2aaa4643df854","sources")
  need(sha(data)==="5a4cb236d33fd943a4358ec7168ffc9ab6b2a34eab192f2178f88966af97408c","result")
  const refs=JSON.parse(sources),answers=JSON.parse(data)
  const out=audit(answers)
  if(process.argv[2]){
    const P=require("./lifetime_model.cjs")()
    const L=require("./progress_update.cjs")(P,require("./lifetime_results.json").patch)
    const ops=require("./progress_select.cjs")(L),trial=require("./progress_select_trial.cjs")
    const parse=require("./dogo_eval.cjs").parse
    const previous=require("./progress_first.json"),dev=require("./progress_select_dev.json")
    for(const key of names){
      const ref=refs[key],buf=fs.readFileSync(path.join(process.argv[2],key+".tsv"))
      need(buf.length===ref.size,"complete source required: "+key)
      const blob=crypto.createHash("sha1").update("blob "+buf.length+"\0").update(buf).digest("hex")
      need(blob===ref.blob,"source blob "+key)
      const raw=buf.toString("utf8")
      const result=trial.experiment(P,L,ops,parse,raw,sha,previous[key])
      need(same(result,answers[key]),"trial "+key)
      const prefix=parse(raw,3584)
      need(prefix.records===previous[key].records&&Buffer.byteLength(prefix.used)===previous[key].bytes,
        "old prefix "+key)
      for(const mode of ["root","half","basic"]){
        const observed=trial.evaluate(P,L,ops,prefix.groups,2048,mode)
        need(same(observed,dev[key][mode]),"development "+key+" "+mode)
      }
    }
  }
  console.log(JSON.stringify({...out,verifiedFullFiles:Boolean(process.argv[2])}))
}
if(typeof module!=="undefined"){
  module.exports=audit
  if(require.main===module)main()
}
