"use strict"
// Finite equivalence classes of already observed decisions. No new audio.
function limits(source){
  const heads=["baseline","tail","onset","loose","final"],hist={},cells=[]
  function check(x){if(!x)throw Error("unexpected panel")}
  for(const v of ["awb","kal","kal16"])for(const mode of ["plain","gain","slow","fast","white25","fast_white25"]){
    const row=source.cells[v][mode]
    const r=[]
    for(let i=0;i<26;i++){
      const s=heads.map(k=>row[k].outputs[i]).join("")
      check(/^[14?]{5}$/.test(s))
      const y=(i===1||i===4)?String(i):"?"
      const b=(hist[s]??={one:0,four:0,off:0,priorRejects:0})
      b[y==="1"?"one":y==="4"?"four":"off"]++
      if(y==="?"&&s[0]==="?")b.priorRejects++
      r.push({s,y})
    }
    cells.push(r)
  }
  const panel=fn=>{
    const a={correct:0,lost:0,wrong:0,aliases:0,newAliases:0,qualified:0}
    for(const row of cells){
      let good=true
      for(const {s,y} of row){
        const h=fn(s)
        if(h!==y)good=false
        if(y==="?"){
          if(h!=="?"){a.aliases++;if(s[0]==="?")a.newAliases++}
        }else{
          if(h===y)a.correct++
          else {if(s[0]===y)a.lost++;if(h!=="?")a.wrong++}
        }
      }
      a.qualified+=Number(good)
    }
    return a
  }
  const vote=(s,k)=>s[0]==="4"?"4":s.split("1").length-1>=k?"1":"?"
  const quorum=panel(s=>s[0]==="4"?"4":s[0]==="1"&&s[3]==="1"?"1":"?")
  const missed=Object.keys(hist).filter(s=>s[0]==="?"&&hist[s].one).sort()
  check(missed.length===2&&missed.includes("?1111")&&missed.includes("???1?"))
  const frontier=[]
  for(let mask=0;mask<4;mask++){
    const take=missed.filter((_,i)=>mask&(1<<i))
    const r=panel(s=>s[0]==="4"?"4":s[0]==="1"&&s[3]==="1"||take.includes(s)?"1":"?")
    // The 7.1.6 numbers are conditional on the development summary, not a replay.
    frontier.push({take,...r,pooledConditional:r.correct+29+(take.includes("?1111")?7:0)})
  }
  let upper=0
  for(const a of Object.values(hist))if(!a.priorRejects)upper+=Math.max(a.one,a.four)
  check(quorum.correct===upper&&!quorum.lost&&!quorum.aliases)
  return {developmentOnly:true,exactOriginalReplay:false,targets:36,nontargets:432,
    heads,hist,zeroNewAliasUpper:upper,quorum,frontier,
    uniform:[1,2,3,4,5].map(k=>({k,...panel(s=>vote(s,k))}))}
}
if(typeof module!=="undefined"){
  module.exports=limits
  if(require.main===module)process.stdout.write(JSON.stringify(limits(require("./noise_read_alt.json")))+"\n")
}
