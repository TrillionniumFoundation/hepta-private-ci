'use strict'
function bundle(get){
 const scope=(file,expose)=>{
    const text=get(file).replace(/^import .*?;?$/gm,'').replace(/^export /gm,'')
    if(/<\/script/i.test(text))throw Error(file)
    return '(()=>{\n'+text+'\nreturn {'+expose+'}\n})()'
 }
 const image=JSON.parse(get('fact_port/guard.weights.json'))
 const script=[
  "'use strict'",
  'const {makeOrgan}='+scope('web_organ/organ.js','makeOrgan'),
  'const {makeRepair}='+scope('web_repair/repair.js','makeRepair'),
  'const {openPreview}='+scope('modal_preview/preview.mjs','openPreview'),
  'const {openSpeech}='+scope('modal_speech/speech.mjs','openSpeech'),
  'const api='+scope('web_desk/control.mjs','makeDesk,cases,names'),
  'const {mount}='+scope('web_desk/ui.mjs','mount'),
  'const image='+JSON.stringify(image).replace(/</g,'\\u003c'),
  'async function start(){const [p,v]=await Promise.all([openPreview(),openSpeech()]);mount(document,api.makeDesk(image),p,v,api,URL,Blob)}',
  "const ready=start().catch(e=>{document.getElementById('loading').textContent='页面校验或初始化未通过。请使用支持 BigInt、Canvas 和音频播放的现代浏览器。';throw e})"
 ].join(';\n')
 const html=get('web_desk/layout.html')
 if(html.split('__ENGINE__').length!==2||/<\/script/i.test(script))throw Error('invalid script')
 return html.replace('__ENGINE__',()=>script)
}
module.exports=bundle
if(typeof require!=='undefined'&&require.main===module){
 const fs=require('node:fs'),path=require('node:path')
 const load=k=>fs.readFileSync(path.join(__dirname,'..',k),'utf8')
 process.stdout.write(bundle(load))
}
