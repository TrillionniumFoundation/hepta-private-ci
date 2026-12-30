'use strict'
// Dependency-free harness for the exact inline script. This does not emulate browser layout or sound.
async function check(html){
 const must=x=>{if(!x)throw Error('page assertion '+checks);checks++}
 let checks=0,segments=0,clips=0,plays=0,released=0
 class Node{
    constructor(){this.children=[];this.attributes={};this.value='';this.hidden=false}
    append(n){this.children.push(n);n.parent=this}
    prepend(n){this.children.unshift(n);n.parent=this}
    replaceChildren(){this.children=[]}
    get lastElementChild(){return this.children.at(-1)}
    remove(){this.parent.children=this.parent.children.filter(n=>n!==this)}
    setAttribute(k,v){this.attributes[k]=v}
    removeAttribute(k){this[k]=''}
    pause(){plays++}
    load(){}
    getContext(type){
      must(type==='2d')
      const line=(x,y)=>{if(!(x>=0&&y>=0&&x<=this.width&&y<=this.height))throw Error('canvas bounds');segments++}
      return {save(){},restore(){},setTransform(){},beginPath(){},clearRect(){},fillRect(){},stroke(){},moveTo:line,lineTo:line}
    }
 }
 const nodes={}
 for(const [s,id] of html.split('<script>')[0].matchAll(/<[^>]*?\bid="([\w]+)"[^>]*>/g)){
    must(!nodes[id])
    const e=nodes[id]=new Node()
    e.hidden=/\bhidden\b/.test(s);e.value=s.match(/\bvalue="([^"]+)"/)?.[1]||''
    for(const k of ['width','height'])e[k]=Number(s.match(new RegExp(k+'="(\\d+)"'))?.[1]||0)
 }
 const doc={getElementById:id=>nodes[id],createElement:()=>new Node()}
 const urls=new Map()
 class Blob{
   constructor([b],opt){must(opt.type==='audio/wav'&&String.fromCharCode(...b.subarray(0,4))==='RIFF');this.size=b.length}
 }
 const url={createObjectURL(b){let id='clip:'+clips++;urls.set(id,b.size);return id},revokeObjectURL(id){must(urls.delete(id));released++}}
 const code=html.split('<script>')[1].split('</script>')[0]
 const env=new Function('document','URL','Blob',code+'\nreturn {ready,api,image,makeOrgan}')(doc,url,Blob)
 await env.ready
 const {api,image}=env
 const click=i=>nodes.examples.children[i].onclick()
 const text=id=>nodes[id].textContent
 must(!nodes.desk.hidden&&nodes.loading.hidden&&nodes.examples.children.length===8)
 const first=text('fullId')
 const expected=['Mira Lake','宁知松','Silver Mark','Amber Crown','青贝','—','—','—']
 const rows=[]
 for(let i=0;i<8;i++){
    click(i)
    must(text('current')===expected[i]&&text('father')===expected[i])
    must(!nodes.tracks.hidden&&urls.size===1)
    if(i>5)must(text('reason').includes('阻止'))
    if(i===0||i===5||i===6){
       must(!nodes.say.disabled)
       nodes.say.onclick()
       must(!nodes.voice.hidden&&urls.get(nodes.voice.src)>1024)
       if(i>5)must(!text('voiceNote').includes('Mira Lake'))
    }
    rows.push([text('status'),text('current'),text('frame')])
 }
 click(0)
 nodes.edit.onclick()
 must(text('current')==='Rowan Sky'&&text('father')==='Mira Lake'&&text('fullId')!==first)
 must(nodes.say.disabled&&!nodes.tracks.hidden&&!nodes.undo.disabled)
 const changed=text('fullId')
 click(1)
 must(text('current')==='宁知松'&&text('fullId')===changed)
 nodes.replacement.value='Cloud Recorder';nodes.edit.onclick()
 must(text('fullId')===changed&&text('current')==='Rowan Sky')
 nodes.replacement.value='Nora Hill';nodes.edit.onclick()
 must(text('current')==='Nora Hill')
 nodes.undo.onclick()
 must(text('current')==='Rowan Sky')
 nodes.undo.onclick()
 must(text('current')==='Mira Lake'&&text('fullId').slice(0,64)===first.slice(0,64)&&text('fullId')!==first)
 const restored=text('fullId')
 must(nodes.undo.disabled)
 nodes.text.value='';nodes.text.oninput()
 must(text('current')==='—'&&urls.size===0&&nodes.tracks.hidden&&nodes.say.disabled)
 const desk=api.makeDesk(image)
 const start=desk.info().state
 must(desk.edit('correct','Rowan Sky',start,false).status==='rejected')
 must(desk.edit('correct','Rowan Sky',start,true).status==='corrected')
 must(desk.edit('correct','Nora Hill',start,true).status==='rejected')
 must(desk.edit('revert','',desk.info().state,true).status==='reverted')
 must(desk.edit('correct','Nora Hill',start,true).status==='rejected')
 must(clips===released&&segments>0)
 return {checks,clips,released,segments,rows,first,changed,restored}
}
module.exports=check
if(typeof require!=='undefined'&&require.main===module){
 const fs=require('node:fs'),path=require('node:path')
 const get=k=>fs.readFileSync(path.join(__dirname,'..',k),'utf8')
 const source=require('./bundle.cjs')(get)
 if(source!==get('web_desk/Hepta_HCSN.html'))throw Error('stale page')
 check(source).then(result=>process.stdout.write(JSON.stringify(result,null,1)+'\n'))
}
