'use strict';
function regress(C,bound,read){
 const kit=C.child(bound,read),cases=[
   [['Place the pencil on the desk.','Close the drawer.'],'the pencil','on desk'],
   [['Place the pencil in the cup.','Close the drawer.'],'the pencil','in cup'],
   [['Place the pencil in the cup.','Move it onto the desk.'],'the pencil','on desk'],
   [['Place the pencil on the desk.','Move it under the chair.'],'the pencil','under chair'],
   [['Pick up the key.','Leave it there.'],'the key',null],
   [['Do not move the phone to the drawer.'],'the phone',null],
   [['Place the notebook on the desk.','Move the notebook to the shelf.'],'the notebook','on shelf']
 ]
 const ok=(x,m)=>{if(!x)throw Error(m)}
 let results=[]
 for(let [ss,target,want]of cases){
   let api=kit.session(ss),t=ss.length-1,seen=[],old=JSON.stringify(api.primary)
   function capture(){
     let x=api.query(t,target)
     ok(x&&!x.primary.length,'target')
     return JSON.stringify(x)
   }
   do{seen.push(capture())}while(api.advance())
   let final=JSON.parse(seen.at(-1)).proposal
   ok(seen.length===7,'steps')
   for(let n=5;n>=0;n--){
     ok(api.undo()&&capture()===seen[n],'reverse')
   }
   ok(api.query(t+1,target)===null&&api.query(t,'not in the input')===null,'unknown')
   ok(api.revoke()===api.primary&&JSON.stringify(api.primary)===old&&api.query(t,target)===null,'revoke')
   results.push({intended:want!==null,any:!!final.length,first:want===null?null:final[0]===want,
      recall:want===null?null:final.includes(want),unjustified:want===null&&!!final.length,allStagesReversed:true})
 }
 return results
}
if(typeof module!=='undefined'&&module.exports){
 module.exports=regress
 if(require.main===module)process.stdout.write(JSON.stringify(regress(require('./child_openpi.cjs'),require('./openpi_bound.cjs'),
    k=>require('node:fs').readFileSync(require('node:path').join(__dirname,k.slice(5)),'utf8')))+'\n')
}
