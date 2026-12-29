// Run from repository root with Node.js 20+. No dependencies beyond built-in modules.
import {need,extractLocked,selectFresh,runFile,summary} from './core.mjs'
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {join} from 'node:path'
const digest=data=>createHash('sha256').update(data).digest('hex')
const read=name=>JSON.parse(fs.readFileSync(name,'utf8'))
const [mode,archive,folder]=process.argv.slice(2)
const root='research/hcsn_byte_role_20261229'
const locks=['scene','universal'].map(key=>read('research/hcsn_byte_'+key+'_20261229/LOCK.json'))
const known=['dev','new'].map(part=>read('research/hcsn_byte_universal_20261229/'+part+'/JUDGED.json'))
need(mode==='dev'||mode==='new','mode')
const data=fs.readFileSync(archive)
need(digest(data)===locks[0].sha256,'zip sha256')
const baseline=extractLocked(data,locks,digest)
const lockData=fs.readFileSync(join(root,'LOCK.json'))
need(digest(lockData)==='eb6498e7d823c4848d66fb5d3520b5c4013581eeb60cd54cfaf50daad91e6cd6','pinned lock')
const selected=mode==='new'?selectFresh(data,baseline,JSON.parse(lockData.toString('utf8')),digest):baseline
fs.mkdirSync(folder)
const results=[]
for(let i=0;i<selected.length;i++) {
  const report=runFile(selected[i],mode==='dev'?known[i<24?0:1]:null)
  fs.writeFileSync(join(folder,String(i).padStart(2,'0')+'.json'),JSON.stringify(report)+'\n',{flag:'wx'})
  results.push(report)
}
const totals=summary(results,mode)
fs.writeFileSync(join(folder,'JUDGED.json'),JSON.stringify(totals)+'\n',{flag:'wx'})
console.log(JSON.stringify({mode,files:totals.files,stats:totals.stats,developmentOnly:mode==='dev',
  primary:totals.decisions.role.primary,expanded:totals.decisions.role.expanded,eligible:totals.eligible,passed:totals.passed}))
