'use strict'
// Enumerate symbolic interventions. No random corpus or acoustic samples.
function check(ok) { if (!ok) throw new Error('symbol audit') }

function run(book, api) {
  const {cells} = book
  const R = api.compile(cells)
  const {frame} = api
  const n = cells.length
  const find = c => cells[R.ids.get(c)]
  const dist = (x,y) => x.reduce((s,v,j)=>s+(v!==y[j]),0)
  const tone = x => [x&7,(x>>3)&7,x>>6]
  const pulses = x => Array.from({length:8},(_,i)=>(x>>i)&1)
  function vote(x, grouped=false) {
    // Two hard baselines: raw tracks or one vote per fault domain.
    const {g,hard} = R.observe(x)
    const seen = (grouped ? [g,hard[2],hard[3]] : hard).filter(v=>v!=null && v>=0)
    for (const v of seen)
      if (seen.filter(w=>v===w).length*2 > seen.length) return R.labels[v]
    return null
  }
  function tally() {
    return {cases:0, recovered:0, ambiguous:0, voteCorrect:0, voteWrong:0,
            voteSilent:0, recoveredFromVoteFailure:0,
            groupedCorrect:0, groupedWrong:0, groupedSilent:0}
  }
  function add(h, observation, original, type, radius) {
    const y = R.read(observation,type,radius)
    check(y.list.includes(original))
    const v = vote(observation), w = vote(observation,true)
    if (w===original) h.groupedCorrect++
    else if (w==null) h.groupedSilent++
    else h.groupedWrong++
    h.cases++
    if (y.value === original) {
      h.recovered++
      if (v !== original) h.recoveredFromVoteFailure++
    } else {
      check(y.value == null && y.list.length > 1)
      h.ambiguous++
    }
    if (v===original) h.voteCorrect++
    else if (v==null) h.voteSilent++
    else h.voteWrong++
  }

  // Validate every projection against direct symbol comparison, including
  // unassigned and parity-invalid observations.
  for (let j=0; j<512; j++) {
    const a = tone(j), t = pulses(j%256)
    const o = R.observe({tone:a,touch:t})
    for (let i=0;i<n;i++) {
      const d = R.losses(o,i)
      check(d[0]===0 && d[1]===dist(a,cells[i].tone) && d[2]===dist(t,cells[i].touch))
    }
  }
  for (const c of cells) {
    const x = R.observe(frame(c))
    for (let i=0;i<n;i++) check(R.losses(x,i)[0]===Number(R.labels[i]!==c.label))
  }

  const masks = []
  for (let m=0;m<16;m++) {
    const g = m&3, both = (m&12)===12
    const domains = [g,m&4,m&8].filter(Boolean)
    const row = {mask:m, domains:domains.length, minAtoms:Infinity,
                 minPairs:0, clean:0, replace:tally(), atom:tally()}
    const cases = cells.map(c=>frame(c,m))
    for (let i=0;i<n;i++) {
      const clean = R.read(cases[i],'atom',0)
      if (m) {check(clean.value===cells[i].label);row.clean++}
      else check(clean.list.length===n)
      for (let j=0;j<n;j++) if (j!==i) {
        const a = cells[i], b = cells[j]
        const d = Number(!!g)+(m&4 ? dist(a.tone,b.tone) : 0)+
                  (m&8 ? dist(a.touch,b.touch) : 0)
        if (j>i) {
          if (d<row.minAtoms) {row.minAtoms=d;row.minPairs=0;row.witness=[a.label,b.label]}
          if (d===row.minAtoms) row.minPairs++
        }
        for (const block of domains) {
          const obs = {...cases[i],...frame(b,block)}
          add(row.replace,obs,a.label,'domain',1)
          if (block===g) add(row.atom,obs,a.label,'atom',1)
        }
      }
      const c = cells[i]
      if (m&4) for (let k=0;k<3;k++) for (let v=0;v<8;v++) if (v!==c.tone[k]) {
        const x = frame(c,m)
        x.tone[k] = v
        add(row.atom,x,c.label,'atom',1)
      }
      if (m&8) for (let k=0;k<8;k++) {
        const x = frame(c,m)
        x.touch[k] ^= 1
        add(row.atom,x,c.label,'atom',1)
      }
    }
    check(row.replace.cases===n*(n-1)*domains.length)
    if (domains.length===3) check(row.replace.ambiguous===0)
    if (row.minAtoms>=3) check(row.atom.ambiguous===0)
    if (both) check(row.minAtoms>=3)
    masks.push(row)
  }

  // One split view consumes the whole geometry error budget, even if ink
  // and the SVG individually look like perfectly valid but different letters.
  const split = tally()
  for (const a of cells) for (const b of cells) if (a!==b) {
    for (const m of [7,11,15]) for (const v of [1,2])
      add(split,{...frame(a,m),...frame(b,v)},a.label,'domain',1)
  }

  const lastStroke = {full:tally(), withoutTone:tally(), collapsed:[]}
  for (const a of cells) {
    if (!a.ink[0]) continue
    const ink = a.ink.slice()
    let k = ink.length-1
    while (ink[k]===0 || (ink[k]&256)) k--
    ink.fill(0,k)
    const damaged = {ink,svg:book.segments(ink)}
    const target = R.observe(damaged).g
    if (target>=0) lastStroke.collapsed.push([a.label,R.labels[target]])
    add(lastStroke.full,{...frame(a),...damaged},a.label,'domain',1)
    add(lastStroke.withoutTone,{...frame(a,11),...damaged},a.label,'domain',1)
  }

  // Exhaustive substitutions at any two different nonvisual positions.
  const two = {}
  for (const mask of [12,15]) {
    const counts = {toneTone:tally(),touchTouch:tally(),toneTouch:tally()}
    for (const c of cells) {
      const change = (x,k,r) => {
        if (k<3) x.tone[k] = (x.tone[k]+r)&7
        else x.touch[k-3] ^= 1
      }
      for (let i=0;i<11;i++) for (let j=i+1;j<11;j++)
        for (let v=1;v<=(i<3?7:1);v++) for (let w=1;w<=(j<3?7:1);w++) {
          const x = frame(c,mask)
          change(x,i,v); change(x,j,w)
          add(i>=3 ? counts.touchTouch : j<3 ? counts.toneTone : counts.toneTouch,
              x,c.label,'atom',2)
        }
    }
    two[mask]=counts
  }

  const other = cells.filter(c=>/^[^A-Za-z0-9 ]$/.test(c.label) && c.label!=='?' &&
                             c.label.charCodeAt(0)<127)
  const candidate = find('?')
  const separations = other.map(c=>[c.label,dist(candidate.tone,c.tone),
                                    dist(candidate.touch,c.touch)])
  const greatest = Math.max(...separations.map(([,a,t])=>a+t))
  const winners = separations.filter(([,a,t])=>a+t===greatest)
  check(winners.length===1 && winners[0][0]==='*')

  // One whole marker was erased. Both geometry views of the other are lost.
  // Test every possible remaining 3-note and 8-width observation, for both states.
  function statusExperiment(second) {
    const byCost = Array.from({length:12},()=>({cases:0, tiedNearest:0,
      wrongNearest:0, acceptAt2:0, wrongAt2:0, acceptAt4:0, wrongAt4:0}))
    const state = ['hypothesis','withdrawn']
    for (let x=0;x<512;x++) for (let y=0;y<256;y++) {
      const sample = {tone:tone(x), touch:pulses(y)}
      const a = R.marker(sample,{},'atom',2,second)
      const b = R.marker(sample,{},'atom',4,second)
      for (let u=0;u<2;u++) {
        const d = a.costs[u], other = a.costs[1-u], bin=byCost[d]
        bin.cases++
        if (other===d) bin.tiedNearest++
        if (other<d) bin.wrongNearest++
        if (a.status===state[u]) bin.acceptAt2++
        if (b.status===state[u]) bin.acceptAt4++
        if (a.status===state[1-u]) bin.wrongAt2++
        if (b.status===state[1-u]) bin.wrongAt4++
        if (d<=2) check(a.status!==state[1-u])
        if (d<=4) check(b.status!==state[1-u])
      }
    }
    return byCost
  }
  const natural = statusExperiment('!'), edited = statusExperiment('*')
  check(edited.slice(0,5).every(x=>x.cases===x.acceptAt4))

  // Sweep every combination of surviving fields in the marker pair.
  const coverage = []
  for (let i=0; i<16; i++) for (let k=0; k<16; k++) {
    const g = Number(!!((i|k)&3))
    const a = Number(!!(i&4))+Number(!!(k&4))
    const t = Number(!!(i&8))+Number(!!(k&8))
    const d = g+3*a+6*t
    const domains = g+Number(a>0)+Number(t>0)
    const x=frame(candidate,i), y=frame(candidate,k)
    check(R.marker(x,y,'atom',0).costs[1]===d)
    check(R.marker(x,y,'domain',0).costs[1]===domains)
    for (let r=0;r<=4;r++) {
      if (!coverage[r]) coverage[r]={radius:r,disjointAtom:0,disjointDomain:0}
      if (d>2*r) coverage[r].disjointAtom++
      if (domains>2*r) coverage[r].disjointDomain++
    }
  }

  // Controlled edit to readout only. Exchange two tactile templates. The
  // acoustic codes differ in one note and the tactile sequences in two bits.
  const iA = R.ids.get('A'), iQ = R.ids.get('青')
  function exchange(w,width,n) {
    for (let k=n+24; k<width; k++) {
      const i=iA*width+k, j=iQ*width+k
      const v=w[i]; w[i]=w[j]; w[j]=v
    }
  }
  const swapped = api.compile(cells,exchange)
  const reverted = api.compile(cells,(...args)=>{exchange(...args);exchange(...args)})
  check(reverted.weights.every((w,i)=>w===R.weights[i]))
  const edits = swapped.weights.reduce((n,w,i)=>n+Number(w!==R.weights[i]),0)
  const changed = []
  for (const c of cells) {
    const x=frame(c,12)
    const before=R.read(x,'atom',1).value, after=swapped.read(x,'atom',1).value
    check(before===c.label && before===reverted.read(x,'atom',1).value)
    if (before!==after) changed.push([before,after])
  }
  check(edits===8 && changed.length===2 && changed[0][1]==='A' && changed[1][1]==='青')
  const mixed={...frame(find('青'),4),...frame(find('A'),8)}
  const wrongProfile={truth:'青', domain:R.read(mixed), atom:R.read(mixed,'atom',1)}
  check(wrongProfile.domain.value===null && wrongProfile.atom.value==='A')

  const name = 'Mira Lake'
  const record = {status:'hypothesis', authority:'DENY_ALL', external_actions:0, answer:name}
  const pending = R.fromAnswer(record), withdrawn = R.encode(name,'withdrawn')
  check(R.receive(pending).label===name && R.receive(withdrawn).label==null)
  const stripped = pending.map((x,i) => i===0||i===pending.length-1 ? {} : x)
  const noState = R.receive(stripped)
  check(noState.status==='unknown' && noState.label===null)
  check(JSON.stringify(pending.slice(1,-1))===JSON.stringify(withdrawn.slice(1,-1)))
  const lostGeometry = pending.map(x => ({tone:x.tone.slice(),touch:x.touch.slice()}))
  lostGeometry[0] = {}
  for (let j=1;j<lostGeometry.length;j++) lostGeometry[j].tone[0] ^= 1
  const survived = R.receive(lostGeometry,'atom',1)
  check(survived.label===name)
  for (let k=0;k<3;k++) lostGeometry[lostGeometry.length-1].touch[k] ^= 1
  const separated = R.receive(lostGeometry,'atom',1,4)
  check(separated.label===name && R.receive(lostGeometry,'atom',1).status==='unknown')
  const sameShapeFault = pending.map((x,i) => ({...x,ink:withdrawn[i].ink,svg:withdrawn[i].svg}))
  check(R.receive(sameShapeFault).label===name)
  const tooMany = withdrawn.map((x,i) => ({...x,tone:pending[i].tone,touch:pending[i].touch}))
  const falseProposal = R.receive(tooMany)
  check(falseProposal.status==='hypothesis' && falseProposal.label===name)
  const collision = {...frame(find('e'),8),...frame(find('é'),3)}
  const list = R.read(collision).list
  check(list.length===2 && vote(collision)==='é')
  const invalid = [
      ()=>R.fromAnswer({answer:name}),()=>R.fromAnswer({...record,status:'missing'}),
      ()=>R.fromAnswer({...record,authority:'allow'}),()=>R.fromAnswer({...record,external_actions:1}),
      ()=>R.fromAnswer({...record,status:'withdrawn'}),
      ()=>R.encode(name),()=>R.encode('A?','hypothesis'),()=>R.encode('*B','hypothesis'),
      ()=>R.encode('x'.repeat(39),'hypothesis'),()=>R.encode(' A','hypothesis'),
      ()=>R.read({tone:[0,0,8]}),()=>R.read({touch:[1]}),()=>R.read({ink:[]}),
      ()=>R.read({svg:[9,9]}),()=>R.read({label:'A'}),()=>R.read({},'auto',1),
      ()=>R.receive([]),()=>R.receive(pending,'domain',-1)]
  for (const test of invalid) {
    let rejected = false
    try { test() } catch { rejected = true }
    check(rejected)
  }
  for (const answer of ['A','Amber Crown','Silver Mark','青贝','宁知松','ÉáéøćėŠš','A'.repeat(38)]) {
    check(R.receive(R.fromAnswer({...record,answer})).label===answer)
  }
  const conflicting=pending.slice()
  conflicting[0]=withdrawn[0]
  check(R.receive(conflicting).status==='unknown')
  return {symbols:n, scoreBits:25600, minAbsoluteScoreFloorPPM:book.marginPPM,
          weightShape:[n,R.width], ones:R.weights.reduce((x,y)=>x+y),
          distanceCacheBytes:R.cacheBytes, masks, split, lastStroke, two,
          markers:{separations, winners, natural, edited, coverage},
          receiverIntervention:{edits,changed,restored:n}, invalidRejected:invalid.length,
          counterexamples:{sharedShapeAndOneLost:[vote(collision),list],
                           noState, wrongProfile, twoDomainsReplaced:falseProposal},
          survived, separated}
}
module.exports = {run}
