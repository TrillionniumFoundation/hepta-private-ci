'use strict'
// Offline consumer of a typed Calc handoff. Only operates on its own new local DB.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),cp=require('node:child_process')
const { DatabaseSync }=require('node:sqlite')
const sha=b=>crypto.createHash('sha256').update(b).digest('hex'),check=(x,k)=>{if(!x)throw Error(k)}
function parse(root){
 const hand=JSON.parse(fs.readFileSync(path.join(root,'handoff.json'))),raw=fs.readFileSync(path.join(root,'wire.bin'))
 check(hand.exact&&hand.episodes===24&&hand.rows===264&&hand.wire===sha(raw),'receipt')
 const lines=raw.toString('ascii').split('\n')
 check(lines.pop()===''&&lines.length===264,'lines')
 let sessions=[]
 for(let i=0;i<24;i++){
   let s=lines.slice(11*i,11*i+11).map(x=>x.split('\t'))
   for(let [j,r]of s.entries()){
     check(r.length===9&&r[0]==='C'+String(i+1).padStart(3,'0')&&r[1]===s[0][1]&&r[2]==='T'+j,'role')
     check(/^[a-z ]{1,40}$/.test(r[1])&&r.slice(4,7).every(x=>/^[a-z0-9 '-]{0,121}$/.test(x)),'vocabulary')
     let possible=['SET','VIEW','SET','ASK','ASK','ASK','READ','UNDO','READ','UNDO','READ'][j]
     check(r[3]===possible||j<3&&r[3]==='ASK','action')
     check(!!r[4]===['SET','VIEW'].includes(r[3])&&(r[7]===''||r[7]==='T0'||r[7]==='T2'),'destination')
     if(j<6)check(r[8]==='-','no history')
     if(j>=7&&j<=9)check(r[8]==='R1','revision')
   }
   sessions.push(s)
 }
 return {sessions,hand}
}
function worker(root,filename,phase){
 const {sessions,hand}=parse(root)
 if(phase==='ingest')check(!fs.existsSync(filename),'occupied')
 else check(fs.existsSync(filename),'missing')
 const db=new DatabaseSync(filename,{readOnly:phase==='inspect'})
 if(phase!=='inspect')db.exec('PRAGMA journal_mode=DELETE; PRAGMA synchronous=FULL;')
 if(phase==='ingest'){
   db.exec('CREATE TABLE location(id TEXT PRIMARY KEY,subject TEXT NOT NULL,base TEXT NOT NULL,value TEXT NOT NULL,source TEXT NOT NULL,revision TEXT NOT NULL)')
   db.exec('CREATE TABLE seen(id TEXT PRIMARY KEY)')
 }
 function get(r){
   return db.prepare('SELECT * FROM location WHERE id=? AND subject=?').get(r[0],r[1])
 }
 function read(r){
   let output=['SET','VIEW'].includes(r[3])?r[4]:''
   let peek=r[3]==='READ'?db.prepare('SELECT value,source FROM location WHERE id=? AND subject=? AND revision=?').get(r[0],r[1],r[8]):null
   let historic=peek?.value||'',from=peek?.source||''
   check(output===r[5]&&historic===r[6]&&from===r[7],'Calc mismatch')
   check(!!historic===!!from,'history marker')
   if(r[3]==='ASK'||r[2]==='T8')check(!output&&!historic&&!from,'old value')
 }
 function digest(){
   let text=sessions.map(([r])=>{
     let a=get(r)
     check(a&&a.base===r[4],'baseline')
     return [a.id,a.subject,a.value,a.source,a.revision].join('\t')+'\n'
   }).join('')
   return sha(text)
 }
 if(phase==='ingest'){
   let put=db.prepare('INSERT INTO location VALUES(?,?,?,?,?,?)')
   let edit=db.prepare("UPDATE location SET value=?,source='T2',revision='R1' WHERE id=? AND subject=? AND revision='R0'")
   db.exec('BEGIN IMMEDIATE')
   for(let s of sessions){
     let r=s[0]
     put.run(r[0],r[1],r[4],r[4],r[4]?'T0':'','R0')
   }
   check(digest()===hand.baseline,'initial')
   for(let s of sessions)for(let t=0;t<=6;t++){
      let r=s[t]
      if(t===2&&r[3]==='SET')check(edit.run(r[4],r[0],r[1]).changes===1,'update')
      read(r)
   }
   check(digest()===hand.edited&&digest()===hand.after_rejections,'read-only commands')
   db.exec('COMMIT')
 }else if(phase==='interrupt'){
   check(digest()===hand.edited,'pre-interruption')
   db.exec("BEGIN IMMEDIATE; UPDATE location SET value='interrupted';")
   check(get(sessions[0][0]).value==='interrupted','visible inside transaction')
   process.exit(73)
 }else if(phase==='restore'){
   check(digest()===hand.edited,'recovery')
   let change=db.prepare("UPDATE location SET value=base,source=CASE WHEN base='' THEN '' ELSE 'T0' END,revision='R2' WHERE id=? AND subject=? AND revision=?")
   let seen=db.prepare('INSERT OR IGNORE INTO seen VALUES(?)')
   db.exec('BEGIN IMMEDIATE')
   let changed=0
   for(let s of sessions){
     let a=s[7],id=a[0]+'-R1-UNDO'
     check(seen.run(id).changes===1,'first message')
     let n=change.run(a[0],a[1],a[8]).changes
     check(n===Number(s[2][3]==='SET'),'compare and set')
     changed+=n
     read(a);read(s[8])
     check(seen.run(id).changes===0,'duplicate reservation')
     check(change.run(s[9][0],s[9][1],s[9][8]).changes===0,'nonrepeatable effect')
     read(s[9]);read(s[10])
   }
   check(changed===21&&digest()===hand.undo,'undo')
   db.exec('COMMIT')
 }else if(phase==='inspect'){
    check(db.prepare('PRAGMA integrity_check').get().integrity_check==='ok','database')
    check(digest()===hand.undo&&db.prepare('SELECT count(*) AS n FROM seen').get().n===24,'closed state')
    for(let s of sessions){
      check(get(s[10]).value===s[0][4],'origin')
      read(s[8]);read(s[10])
      check(get([s[0][0],'unlisted fictional subject'])===undefined,'unknown')
    }
 }else throw Error('phase')
 db.close()
}
function run(root,folder){
 process.umask(0o077)
 fs.mkdirSync(folder,{mode:0o700})
 let target=path.resolve(folder,'state.db')
 let start=process.hrtime.bigint(),times={}
 for(let phase of ['ingest','interrupt','restore','inspect']){
   let t=process.hrtime.bigint()
   let p=cp.spawnSync(process.execPath,['--no-warnings',__filename,path.resolve(root),target,phase],{timeout:15000,encoding:'utf8'})
   check(p.status===(phase==='interrupt'?73:0)&&!p.signal,'phase '+phase)
   times[phase]=Number(process.hrtime.bigint()-t)/1e9
 }
 const hand=parse(root).hand
 return {schema:'independent local test only',node:process.version,sqlite:process.versions.sqlite,
    phases:4,exit_during_uncommitted_transaction:73,rows:hand.rows,denied_blank:hand.ask_blank,
    marked_explicit_reads:hand.history_tagged,stale_history_blocked:24,updates:21,restored:21,unchanged:3,
    duplicate_undo_blocked:24,wrong_subject_missing:24,state_hashes_equal:true,readonly_inspection:true,
    seconds:Number(process.hrtime.bigint()-start)/1e9,stageSeconds:times}
}
if(require.main===module){
 let [root,dest,phase]=process.argv.slice(2)
 if(phase)worker(root,dest,phase)
 else process.stdout.write(JSON.stringify(run(root,dest))+'\n')
}