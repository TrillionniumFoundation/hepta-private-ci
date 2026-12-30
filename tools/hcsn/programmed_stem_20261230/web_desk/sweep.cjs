'use strict'
async function run(html,typed) {
 // Test the bundled controller independently. No DOM is needed to run the controller.
 const code=html.split('<script>')[1].split('</script>')[0].split('async function start(){const [p,v]=')[0]
 const {api,image}=new Function(code+'\nreturn {api,image}')()
 const before=api.makeDesk(image),after=api.makeDesk(image)
 const fix=after.edit('correct','Rowan Sky',after.info().state,true)
 if(fix.status!=='corrected')throw Error('write')
 const words={17:'country',27:'citizenship',30:'continent',36:'capital',37:'official language',38:'currency',50:'author',108:'employer',159:'headquarters',169:'CEO',178:'developer'}
 const en=(s,r)=>'What is the '+r.slice().reverse().map(p=>words[p]).join(' of the ')+' of '+s+'?'
 const solved=[],different=[]
 let total=0,diff=0,kept=[],bad=0,shifts=0,dropped=0,covered=0,recall=0
 function visit(path,s){
   if(path.length>=2) {
      total++
      const q=en(s,path),a=before.query(q),b=after.query(q)
      if(![a,b].every(t=>t.expected.join()===path.join()))throw Error('parse')
      const sensitive=(s==='Arin Field'?'108,169':'50,108,169')
      const hit=path.join()===sensitive
      const gained=a.out.answer!==b.out.answer
      if(gained){
         if(!hit||a.out.answer!=='Mira Lake'||b.out.answer!=='Rowan Sky')throw Error('wrong update')
         kept.push(q)
      }
      if(hit){if(!gained)throw Error('lost update');recall++}
      if(a.verified||b.verified)covered++
      if(a.mismatch||b.mismatch)dropped++
      if(a.seen.join()===sensitive&&a.received==='hypothesis'&&b.received==='hypothesis'){
          diff++
          if(hit)solved.push([s,path.slice(),a.seen]);else{
            different.push([s,path.slice(),a.seen]);bad++
            if(!(a.mismatch&&b.mismatch&&!a.out.answer&&!b.out.answer))throw Error('leak')
            if(new Set(path).size!==path.length)shifts++
          }
      }
   }
   if(path.length<4)for(const n of Object.keys(words))visit([...path,+n],s)
 }
 for(const s of ['Arin Field','Opal Handbook'])visit([],s)
 if(typed){
    const key=a=>a.map(v=>JSON.stringify(v)).sort().join('\n')
    if(key(different)!==key(typed.mismatches)||key(solved)!==key(typed.matches))throw Error('coverage mismatch')
 }
 return {compared:!!typed,total,reads:2*total,covered,dropped,targetRelationRead:diff,bad,repeats:shifts,recall,kept}
}
module.exports=run
if(typeof require!=='undefined'&&require.main===module){
 const html=require('node:fs').readFileSync(require('node:path').join(__dirname,'Hepta_HCSN.html'),'utf8')
 run(html,require('../web_impact/RESULTS.json').typed).then(v=>process.stdout.write(JSON.stringify(v,null,1)+'\n'))
}
