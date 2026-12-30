// Independent English full walk for one anchor. No mask or candidate pruning.
import {makeOrgan} from "../web_organ/organ.js";
const verbs={17:"country",27:"citizenship",30:"continent",36:"capital",37:"official language",38:"currency",
             50:"author",108:"employer",159:"headquarters",169:"CEO",178:"developer"};
const keys=Object.keys(verbs).map(Number);
const encode=JSON.stringify;
export function fullAnchor(data,request,report){
  const {subject,edge}=request;
  const [a,r,b,s,t]=edge;
  const index=data.groups.findIndex(g=>g.some(([x,p,y])=>data.labels[x-1]===a&&"P"+p===r&&data.labels[y-1]===b));
  const group=data.groups[index].map(([x,p,y])=>data.labels[x-1]===a&&"P"+p===r?
    [a,s,t]:[data.labels[x-1],"P"+p,data.labels[y-1]]);
  const h=makeOrgan(data);
  const v=h.dispatch({op:"state",lane:"parent"}).state;
  const lane="second";
  let expected=h.dispatch({op:"fork",lane:"parent",name:lane,expected:v}).state;
  expected=h.dispatch({op:"drop",lane,index,expected}).state;
  if(!h.dispatch({op:"add",lane,group,expected}).state)throw Error("setup");
  const claims=new Map(report.changes.filter(z=>z.subject===subject&&z.lang==="en").map(z=>[encode(z.rels),z]));
  let count=0,positive=0,changed=0,wrong=0,first=null;
  for(let depth=2;depth<=4;depth++){
    for(let i=0;i<Math.pow(keys.length,depth);i++){
      let code=i,rels=[],words=[];
      for(let k=0;k<depth;k++){
        let p=keys[code%keys.length];rels.push(p);words.unshift(verbs[p]);code=Math.floor(code/keys.length);
      }
      const text="What is the "+words.join(" of the ")+" of "+subject+"?";
      const response=["parent",lane].map(place=>{
        const a=h.dispatch({op:"query",lane:place,text});
        if(!Array.isArray(a.relations))throw Error("unscored");
        return {status:a.status,answer:a.answer,relations:a.relations};
      });
      count++;
      if(response.some(z=>z.answer!==null))positive++;
      const declared=claims.get(encode(rels));
      const value=r=>encode([r.answer,r.relations]);
      const step=value(response[0])!==value(response[1]);
      if(step)changed++;
      if(step!==!!declared||declared&&
        (encode(response[0])!==encode(declared.before)||encode(response[1])!==encode(declared.after))){
        wrong++;if(!first)first={text,response};
      }
    }
  }
  return {subject,count,positive,changed,wrong,first};
}
