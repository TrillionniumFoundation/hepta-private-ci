'use strict'
// Post-hoc only. Explicitly consumes labels and never edits frozen model or benchmark files.
const fs=require('node:fs'),a=require('node:assert/strict'),crypto=require('node:crypto')
const {predict,direct}=require('./sail_front.cjs')
const {project}=require('./sail_project.cjs')
const sha=s=>crypto.createHash('sha256').update(s).digest('hex')
const stamp=x=>sha(JSON.stringify(x))
const refpins={
  jelly:'00638dad93deede6304d206ba5527f8fa0a204aa56698cd5f08f9e58dbe90d23',
  l:'1c964a39f302bb6337da1913b433f326fbd9966e5b9927eae783221a14d241c1',
  grid:'be1c0d7088f5f6c2bdb5c1419590e2caff173b5f0f0f1a5b7101f500917fa65b'
}
function nextRow(prev,word,gold){
  for(const c of word){
    const b=[prev[0]+1]
    for(let j=0;j<gold.length;j++){
      b.push(Math.min(prev[j]+Number(c!==gold[j]),b[j]+1,prev[j+1]+1))
    }
    prev=b
  }
  return prev
}
// Min-plus dynamic program over the product of finite sentence-level candidate sets.
function best(sets,gold){
  let v=Array.from({length:gold.length+1},(_,i)=>i)
  for(const opts of sets){
    const next=v.map(()=>Infinity)
    for(const option of opts){
      const w=nextRow(v,option,gold)
      for(let i=0;i<w.length;i++)next[i]=Math.min(next[i],w[i])
    }
    v=next
  }
  return v.at(-1)
}
const dist=(s,t)=>best([[s]],t)
const count=(l,fn)=>l.reduce((n,v,i)=>n+Number(fn(v,i)),0)
const collapseF=s=>s.replace(/F+/g,'F')
const turns=s=>s.replace(/F/g,'')
const skeleton=s=>s.replace(/(.)\1+/g,'$1')
function exhaustive(){
  const A=[['','L'],['F','LF','RF'],['R','L','F'],['FF',''],['','L','FL']]
  const words=['']
  for(let n=0;n<4;n++)for(const p of words.filter(s=>s.length===n))
    for(const t of 'FLR')words.push(p+t)
  let trials=0
  for(let n=0;n<=5;n++){
    const sets=A.slice(0,n),candidates=sets.reduce((p,q)=>p.flatMap(s=>q.map(t=>s+t)),[''])
    for(const g of words){
      // Independent 2D edit DP for all complete concatenations.
      let cost=Infinity
      for(const h of candidates){
        const d=Array.from({length:g.length+1},(_,i)=>[i])
        for(let j=0;j<h.length;j++)d[0].push(j+1)
        for(let i=1;i<=g.length;i++)for(let j=1;j<=h.length;j++)
          d[i][j]=Math.min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+Number(g[i-1]!==h[j-1]))
        cost=Math.min(cost,d.at(-1).at(-1))
      }
      a.equal(best(sets,g),cost)
      trials++
    }
  }
  a.equal(best([['F','L'],['R','F']],'FF'),0)
  a.equal(best([['F','L'],['R','F']],'LF'),0)
  a.equal(best([['F','L'],['R','F']],'RL'),2)
  return trials
}
// Position trace modulo redundant in-place turns. A heading is recorded at every F.
function vision(word,d=0){
  const sequence=[]
  for(const t of word){
    if(t==='F')sequence.push(d)
    else d=(d+(t==='L'?3:1))%4
  }
  return [sequence,d]
}
function motion(sets,goal,replaceF){
  const [path,end]=vision(goal)
  function advance(n,d){
    while(n<path.length&&path[n]===d)n++
    return n
  }
  let states=new Set([0])
  for(const choices of sets){
    const fresh=new Set()
    for(const state of states)for(const phrase of choices){
      let d=state%4,n=state>>2,ok=true
      if(replaceF)n=advance(n,d)
      for(const t of phrase){
        if(t==='F'){
          if(replaceF)continue
          if(path[n]!==d){ok=false;break}
          n++
        }else{
          d=(d+(t==='L'?3:1))%4
          if(replaceF)n=advance(n,d)
        }
      }
      if(ok)fresh.add(4*n+d)
    }
    states=fresh
  }
  return {moves:[...states].some(v=>(v>>2)===path.length),pose:states.has(4*path.length+end)}
}
function routeControls(){
  // Enumerate turn strings and distribute a fixed number of forward steps over all gaps.
  const routes=['']
  for(let n=0;n<4;n++)for(const q of routes.filter(w=>w.length===n))
    for(const t of 'FLR')routes.push(q+t)
  function distributions(rot,k){
    if(!rot)return ['F'.repeat(k)]
    const out=[]
    for(let j=0;j<=k;j++)for(const rest of distributions(rot.slice(1),k-j))
      out.push('F'.repeat(j)+rot[0]+rest)
    return out
  }
  function independent(s){
    let dx=0,dy=1
    const v=[]
    for(const c of s){
      if(c==='F')v.push(dx+','+dy)
      if(c==='R')[dx,dy]=[dy,-dx]
      if(c==='L')[dx,dy]=[-dy,dx]
    }
    return [v.join('|'),dx+','+dy]
  }
  let tested=0
  const samples=[[['L','FF','LF'],['FR','RL','L']], [['F','LL'],['R','FFL','F'],['','L','R']]]
  for(const sets of samples)for(const g of routes)for(const flexible of [false,true]){
    const [path,tail]=independent(g)
    let moves=false,pose=false
    const choices=sets.reduce((p,q)=>p.flatMap(s=>q.map(t=>s+t)),[''])
    for(const c of choices){
      const versions=flexible?distributions(turns(c),g.length-turns(g).length):[c]
      for(const w of versions){
        const [v,d]=independent(w)
        moves||=v===path
        pose||=v===path&&d===tail
      }
    }
    a.deepEqual(motion(sets,g,flexible),{moves,pose})
    tested++
  }
  return tested
}
function zero(){
  return {routes:0,steps:0,wordsEmpty:0,lines:0,movingLines:0,
    legal:0,noMapLegal:0,ground:0,teacherGround:0,teacherLegal:0,teacherWins:0,teacherLosses:0,
    legalCost:0,teacherCost:0,groundCost:0,teacherGroundCost:0,
    linesFree:0,linesTeacher:0,linesWon:0,linesLost:0,linesUnreachable:0,linesEmptyAtEveryPose:0,
    anyFree:0,anyNoNamed:0,anyDistance:0,anySkeleton:0,anyTurns:0,allTooFewTurns:0,
    product:0,productCost:0,allPoses:0,allPosesCost:0,
    productTurns:0,allPosesTurns:0,allPosesTurnsCost:0,
    allPosesMarked:0,allPosesMissingLine:0,allPosesNoComplete:0,
    legalWrongNoCandidate:0,legalWrongNonempty:0,allPosesOrTeacher:0,motionPose:0,motionOnly:0,flexPose:0,flexOnly:0}
}
function replay(cells,p,lines,mode='ground'){
  return predict(cells,p,lines,mode).map(direct)
}
function run(blind,ref,pred){
  const {cells,routes}=blind,name=ref.source.name
  const seal=sha(JSON.stringify(pred)+'\n')
  a.equal(refpins[name],seal)
  a.equal(pred.input,stamp(blind));a.equal(ref.input,pred.input)
  const methods=Object.keys(pred.methods)
  a.equal(methods.length,9)
  const starts=Object.keys(cells).flatMap(k=>Array.from({length:4},(_,j)=>[...k.split(',').map(Number),j]))
  const bands={short:zero(),long:zero(),longCoherent:zero()}
  const cache=new Map()
  for(const [i,{start,text}] of routes.entries()){
    const Y=ref.labels[i],lines=Y.map(row=>row.action),goal=lines.join(''),n=goal.length
    const get=k=>pred.methods[k][i].actions
    const official=get('legal').join(''),raw=get('ground')
    a.deepEqual(raw,replay(cells,start,text))
    a.deepEqual(get('legal'),project(cells,start,raw))
    const teacher=Y.map(({poses},j)=>replay(cells,poses[0],[text[j]])[0])
    // This teacher receives only the start pose of its own line. A single final
    // projection from the true route origin leaves the projection regime unchanged.
    const corrected=project(cells,start,teacher).join('')
    const noMap=Y.map(({poses},j)=>replay(cells,poses[0],[text[j]],'no_map')[0])
    a.deepEqual(noMap,get('no_map'))
    a.deepEqual(project(cells,start,noMap),get('legal_no_map'))
    const whole=methods.map(k=>get(k).join(''))
    const free=text.map((_,j)=>new Set(methods.map(k=>get(k)[j])))
    const superset=text.map((q,j)=>{
      if(!cache.has(q))cache.set(q,new Set(starts.map(p=>replay(cells,p,[q])[0])))
      const choices=cache.get(q)
      a(choices.has(teacher[j])&&choices.has(raw[j]))
      return new Set([...free[j],...choices])
    })
    const coarse0=best(free,goal),coarse=best(superset,goal)
    const subset=(sets,fn)=>sets.map(u=>new Set([...u].map(fn)))
    const l0=best(subset(free,turns),turns(goal)),l=best(subset(superset,turns),turns(goal))
    const hasMarked=lines.every((s,j)=>superset[j].has(s))
    a(coarse<=coarse0&&coarse0<=dist(official,goal)&&l<=l0&&l<=coarse)
    a(!hasMarked||coarse===0)
    const row=zero(),yes=v=>Number(n>0&&v)
    row.routes=1;row.steps=n;row.wordsEmpty=Number(n===0)
    row.lines=lines.length;row.movingLines=count(lines,v=>v.length>0)
    row.legal=yes(official===goal);row.noMapLegal=yes(get('legal_no_map').join('')===goal)
    row.ground=yes(raw.join('')===goal);row.teacherGround=yes(teacher.join('')===goal)
    row.teacherLegal=yes(corrected===goal)
    row.teacherWins=yes(row.teacherLegal&&!row.legal);row.teacherLosses=yes(!row.teacherLegal&&row.legal)
    row.legalCost=dist(official,goal);row.teacherCost=dist(corrected,goal)
    row.groundCost=dist(raw.join(''),goal);row.teacherGroundCost=dist(teacher.join(''),goal)
    row.linesFree=count(lines,(s,j)=>s===raw[j])
    row.linesTeacher=count(lines,(s,j)=>s===teacher[j])
    row.linesWon=count(lines,(s,j)=>s===teacher[j]&&s!==raw[j])
    row.linesLost=count(lines,(s,j)=>s!==teacher[j]&&s===raw[j])
    row.linesUnreachable=count(lines,(s,j)=>!superset[j].has(s))
    row.linesEmptyAtEveryPose=count(lines,(s,j)=>s.length>0&&[...cache.get(text[j])].every(t=>t===''))
    row.anyFree=yes(whole.includes(goal))
    row.anyNoNamed=yes(methods.some(k=>!['station','named'].includes(k)&&get(k).join('')===goal))
    row.anyDistance=yes(whole.some(t=>collapseF(t)===collapseF(goal)))
    row.anySkeleton=yes(whole.some(t=>skeleton(t)===skeleton(goal)))
    row.anyTurns=yes(whole.some(t=>turns(t)===turns(goal)))
    row.allTooFewTurns=yes(whole.every(t=>turns(t).length<turns(goal).length))
    row.product=yes(coarse0===0);row.productCost=coarse0
    row.allPoses=yes(coarse===0);row.allPosesCost=coarse
    row.productTurns=yes(l0===0);row.allPosesTurns=yes(l===0);row.allPosesTurnsCost=l
    row.allPosesMarked=yes(hasMarked);row.allPosesMissingLine=yes(!hasMarked)
    row.allPosesNoComplete=yes(coarse>0)
    row.legalWrongNoCandidate=yes(!row.legal&&coarse>0)
    row.legalWrongNonempty=yes(!row.legal)
    row.allPosesOrTeacher=yes(coarse===0||corrected===goal)
    const sameMotion=motion(superset,goal,false),flex=motion(superset,goal,true)
    a(coarse>0||sameMotion.pose)
    a(l>0||flex.pose)
    a(!sameMotion.pose||flex.pose)
    a(!sameMotion.moves||flex.moves)
    row.motionPose=yes(sameMotion.pose);row.motionOnly=yes(sameMotion.moves)
    row.flexPose=yes(flex.pose);row.flexOnly=yes(flex.moves)
    let aligned=true
    for(let j=0;j<Y.length;j++){
      if(j&&Y[j-1].poses.at(-1).join(',')!==Y[j].poses[0].join(','))aligned=false
      for(let z=0;z<Y[j].action.length;z++){
        const [x,y,d]=Y[j].poses[z],t=Y[j].action[z]
        const step=t==='F'?cells[x+','+y].edges[d]?.next:[x,y]
        if(!step||step.concat((d+(t==='F'?0:t==='L'?3:1))%4).join(',')!==Y[j].poses[z+1].join(','))aligned=false
      }
    }
    for(const band of n<8?['short']:aligned?['long','longCoherent']:['long'])
      for(const k in row)bands[band][k]+=row[k]
  }
  return {split:name,input:pred.input,prediction:seal,publicPoses:starts.length,checks:exhaustive(),motionChecks:routeControls(),bands}
}
module.exports={run,best,exhaustive}
if(require.main===module){
  const [input,ref,path]=process.argv.slice(2)
  console.log(JSON.stringify(run(...[input,ref,path].map(p=>JSON.parse(fs.readFileSync(p,'utf8'))))))
}
