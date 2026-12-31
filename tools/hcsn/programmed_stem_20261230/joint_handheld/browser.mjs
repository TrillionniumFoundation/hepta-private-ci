// A private Chrome process with a pipe owned by this test, no debug network listener.
import {spawn} from 'node:child_process'
import fs from 'node:fs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'

export async function launch(filename) {
  const home=fs.mkdtempSync(path.join(process.env.TMPDIR||process.cwd(),'private-'))
  const exe='/usr/bin/google-chrome'
  const proc=spawn(exe,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
    '--disable-extensions','--disable-background-networking','--disable-sync','--disable-component-update',
    '--disable-features=MediaRouter,OptimizationGuideModelDownloading','--disable-breakpad',
    '--remote-debugging-pipe','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND',
    '--user-data-dir='+path.join(home,'profile'),'about:blank'],
    {cwd:home,stdio:['ignore','ignore','pipe','pipe','pipe'],env:{HOME:home,LANG:'C.UTF-8',
      PATH:'/usr/bin:/bin',TMPDIR:home,XDG_RUNTIME_DIR:home,XDG_CONFIG_HOME:path.join(home,'config'),
      XDG_CACHE_HOME:path.join(home,'cache'),XDG_DATA_HOME:path.join(home,'data'),DBUS_SESSION_BUS_ADDRESS:'unix:path='+path.join(home,'none')}})
  let tick=0,stash='',sessionId,failure=''
  const tasks=new Map()
  for(const ch of proc.stdio.slice(3))ch.on('error',()=>{})
  proc.stderr.on('data',b=>{if(failure.length<900)failure+=b.toString().replaceAll(home,'TEMP')})
  proc.stdio[4].setEncoding('utf8')
  proc.stdio[4].on('data',s=>{
    stash+=s
    let j
    while((j=stash.indexOf('\0'))!==-1){
      const m=JSON.parse(stash.slice(0,j))
      stash=stash.slice(j+1)
      const t=tasks.get(m.id)
      if(t){tasks.delete(m.id);clearTimeout(t.timer)
        if(m.error)t.reject(new Error(m.error.message))
        else t.resolve(m.result)}
    }
  })
  const cleanup=()=>fs.rmSync(home,{force:true,recursive:true,maxRetries:4,retryDelay:90})
  const done=new Promise(resolve=>proc.once('close',()=>{
    for(const t of tasks.values()){clearTimeout(t.timer);t.reject(new Error('browser exited '+failure))}
    resolve()
  }))
  const call=(method,params={},channel=sessionId)=>new Promise((resolve,reject)=>{
    const id=++tick
    const timer=setTimeout(()=>{tasks.delete(id);reject(new Error('timeout '+method))},method==='Browser.getVersion'?65000:method==='Browser.close'?3000:20000)
    tasks.set(id,{timer,resolve,reject})
    proc.stdio[3].write(JSON.stringify({id,method,params,sessionId:channel||undefined})+'\0')
  })
  async function close(){
    if(proc.exitCode===null && proc.signalCode===null){
      try{await call('Browser.close',{},null)}catch{}
      const timer=setTimeout(()=>proc.kill('SIGTERM'),4000)
      await done
      clearTimeout(timer)
    }
    cleanup()
  }
  try{
    const info=await call('Browser.getVersion')
    const {targetId}=await call('Target.createTarget',{url:'about:blank'})
    sessionId=(await call('Target.attachToTarget',{targetId,flatten:true})).sessionId
    await call('Page.enable')
    await call('Network.enable')
    await call('Network.emulateNetworkConditions',{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0})
    await call('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2})
    const load=()=>call('Page.navigate',{url:pathToFileURL(filename).href})
    const evaluate=async expression=>{
      const m=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true})
      if(m.exceptionDetails)throw new Error(m.exceptionDetails.text)
      return m.result.value
    }
    return {call,close,major:info.product.split('.')[0],load,evaluate}
  }catch(e){await close();throw e}
}
