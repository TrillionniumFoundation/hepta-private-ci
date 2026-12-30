export function mount(doc,desk,preview,speech,api,URL,Blob) {
 const $=id=>doc.getElementById(id)
 const set=(id,v)=>{$(id).textContent=v}
 const el=(tag,s,root)=>{const node=doc.createElement(tag);node.textContent=s;root.append(node);return node}
 const {cases,names}=api
 const links={}
 let last=null,model=desk.info()
 const short=s=>s.id.slice(0,12)+' · '+s.epoch
 function reset(id){
    const node=$(id)
    node.pause();node.removeAttribute('src');node.load()
    if(links[id])URL.revokeObjectURL(links[id])
    links[id]=null
 }
 function wav(id,bytes){
    const url=URL.createObjectURL(new Blob([bytes],{type:'audio/wav'}))
    links[id]=url;$(id).src=url;$(id).volume=.24
 }
 function disableSound(){
    reset('tone');reset('voice');$('voice').hidden=true;$('say').disabled=true
    $('tracks').hidden=true;$('noMedia').hidden=false
    set('voiceNote','');set('frame','')
    last=null
 }
 function media(record){
    try{
       const packet=preview.emit(record)
       const check=preview.read(packet)
       if(check.status!==(record.answer?'hypothesis':'rejected'))throw Error('frame mismatch')
       for(const track of ['ink','audio','touch'])preview.draw($(track),packet,{track,color:'#13665f',marker:'#b74a21'})
       wav('tone',packet.wav);$('tracks').hidden=false;$('noMedia').hidden=true
       set('frame',packet.touch.length+' ms · 状态已回读')
    }catch{set('frame','没有可用的四轨输出')}
    const speakable=speech.canSpeak(record)
    $('say').disabled=!speakable
    if(speakable)last=record
    set('voiceNote',speakable?'点击生成后可手动播放。合成器只读英文，音频不代表外部确认。':'名称或状态超出英文词表，本次不生成英语。')
 }
 function log(title,explain){
    const item=doc.createElement('li')
    el('b',title,item);el('span',explain,item);el('code',short(model.state),item)
    $('events').prepend(item)
    if($('events').children.length>6)$('events').lastElementChild.remove()
 }
 function paint(){
    const text=$('text').value.trim()
    disableSound()
    for(const [i,b] of Array.from($('examples').children).entries())b.setAttribute('aria-pressed',String(text===cases[i][1]))
    const a=desk.query(text,true),b=desk.query(text)
    model=desk.info()
    set('status',b.verified?'已核对 · 候选':b.mismatch?'关系不符 · 拦截':'未作答')
    $('status').className='tag'+(b.verified?'':' warn')
    set('father',a.out.answer||'—');set('current',b.out.answer||'—')
    set('lane',model.state.epoch?'子细胞 · 工作副本':'工作副本 · 尚未分裂')
    set('root',short(model.original));set('weight',short(model.state));set('fullId',model.state.id+' · '+model.state.epoch)
    set('edge',model.ceo);set('revision','已应用 '+model.revision+' 次')
    $('undo').disabled=!model.revision
    const path=$('path');path.replaceChildren()
    let reason=''
    if(b.verified) {
       const labels=names(b.expected)
       b.path.forEach((name,i)=>{el('span',name,path);if(i<labels.length)el('small',labels[i],path)})
    }else if(b.mismatch) {
       reason='问题要求 '+(names(b.expected).join(' → ')||'未识别的关系')+'。模型返回 '+(names(b.seen).join(' → ')||'空路径')+'。已阻止名称输出。'
    }else reason=text?'没有可核验的候选。请检查主体、关系与问句格式。':'请输入问题或选择上方示例。'
    set('reason',reason)
    if(text)media(b.out)
 }
 function choose(i){$('text').value=cases[i][1];paint()}
 function update(op){
   const expected=model.state
   const a=desk.edit(op,$('replacement').value.trim(),expected,true)
   model=desk.info()
   if(a.status==='corrected'){
     const detail=a.attempts.at(-1)
     log('已更新工作副本',a.writes+' 次权重写入，'+detail.retained+' 个保留问题与 '+detail.canonical+' 条规范检查通过。')
   }else if(a.status==='reverted'){
     log('已撤回',a.undos+' 次逆操作，'+a.restored+' 条查询恢复。版本序号继续增加。')
   }else if(a.status==='unchanged'){
     log('权重未变化','新旧值相同。')
   }else log('本次未写入',a.reason==='name'?'请使用 2 或 3 个英文单词组成的新名称，避免与已有实体重名。':'验证拒绝本次编辑。记录码 '+a.reason)
   choose(0)
 }
 $('edit').onclick=()=>update('correct')
 $('undo').onclick=()=>update('revert')
 $('run').onclick=paint
 $('text').oninput=()=>{
    disableSound();$('noMedia').hidden=true
    set('status','待重新核对');$('status').className='tag warn'
    for(const b of $('examples').children)b.setAttribute('aria-pressed','false')
    set('father','—');set('current','—');set('reason','');$('path').replaceChildren()
 }
 $('text').onkeydown=e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();paint()}}
 $('say').onclick=()=>{
    if(!last)return
    $('say').disabled=true
    try{
      const t=speech.fromAnswer(last)
      wav('voice',t.wav);$('voice').hidden=false
      set('voiceNote',t.spoken+'　合成语音可能听不清 Maybe。判决以文字为准。')
    }catch{set('voiceNote','此记录没有可用的合成语音。')}
 }
 $('voice').onplay=()=>$('tone').pause()
 $('tone').onplay=()=>$('voice').pause()
 cases.forEach(([name],i)=>{let b=el('button',name,$('examples'));b.onclick=()=>choose(i)})
 log('原始权重已加载','本次会话的父细胞保持只读。')
 choose(0)
 $('desk').hidden=false;$('loading').hidden=true
}
