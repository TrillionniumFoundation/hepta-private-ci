// In an ES module host, pass the parsed guard.weights.json and optionally house.weights.json.
// runOrganTests(guard,house) throws on failure and otherwise returns a deterministic summary.
// No device calls, file system, global state, transport, injected library or fixture lookup.
import {makeOrgan,inspectHead} from "./organ.js";

export function runOrganTests(guard,house) {
  const require=(x,why)=>{if(!x)throw Error(why)};
  const clone=x=>JSON.parse(JSON.stringify(x));
  const eq=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  const snapshot=JSON.stringify(guard);
  const input=clone(guard),h=makeOrgan(input);
  input.groups.length=0;input.labels.fill("changed");input.head="";
  let calls=0,rejected=0;
  const versions=new Map();
  function send(message){
    const ans=h.dispatch(message);
    calls++;
    require(ans.authority==="DENY_ALL"&&ans.external_actions===0,"authority");
    if(ans.status==="rejected")rejected++;
    if(ans.state)versions.set(ans.lane,clone(ans.state));
    return ans;
  }
  function op(op,lane="child",kwargs={}){
    const isWrite=!["state","query"].includes(op);
    return send({op,lane,...(isWrite?{expected:versions.get(lane)}:{}),...kwargs});
  }
  function reject(res){
    require(res.status==="rejected"&&!res.state&&res.answer===undefined,"rejection");
  }
  function check(text,answer,lane="child",rels=null){
    const got=op("query",lane,{text,expected:versions.get(lane)});
    require(got.answer===answer && (answer!==null)===(got.status==="hypothesis"),"query "+text);
    if(rels!==null)require(eq(got.relations,rels),"relation order");
    if(answer===null)require(!got.relations.length,"abstention");
    return got;
  }
  const root=op("state","parent").state;
  require(root.id==="e9125f85a5cb03d66be634afcf169c990a112ceefd2df8b5f86d7c8fc576dc01"&&root.epoch===0,"initial");
  for(const name of ["child","sibling"])require(eq(op("fork","parent",{name}).state,root),"daughter");
  const q="Who is the CEO of the employer of Arin Field?";
  const zh="「青禾手册」的作者的雇主的首席执行官是谁？";
  const missing="Who is the CEO of Arin Field?";
  const fixtures=[
    [q,"Mira Lake",[108,169]],
    [zh,"宁知松",[50,108,169]],
    ["Which currency is used in the country of the headquarters of the developer of Cloud Recorder?",
      "Silver Mark",[178,159,17,38]],
    [missing,null,[]],
    ["「假 海星城」的所在国的货币是什么？",null,[]],
    ["「海星城」的所在国的货币是什么？","青贝",[17,38]],
    ["「栖林工坊」的总部的所在国的货币是什么？","青贝",[159,17,38]]
  ];
  const initial=fixtures.map(([text,label,rel])=>check(text,label,"child",rel).status);
  require(initial[3]==="declined"&&initial[4]==="signature","missing evidence");
  reject(op("drop","parent",{index:4}));
  const conflict=op("add","child",{group:[["Lumen Works","P169","Rowan Sky"]]}).state;
  require(conflict.id==="54efd45d6047daf514c7f04bda3636deb26be561b691c3653a1203f1cfdb9a07"&&conflict.epoch===1,"conflict");
  check(q,null);check(q,"Mira Lake","parent");check(q,"Mira Lake","sibling");
  reject(op("drop","child",{index:4,expected:root}));
  const current=op("drop","child",{index:4}).state;
  require(current.id==="16dbe983fa1f7f221fc6e762da57d89ca62ab286d039f6ab678a7bbc88590c92"&&current.epoch===2,"replacement");
  check(q,"Rowan Sky");
  const grand=op("fork","child",{name:"grandchild"}).state;
  require(grand.id===current.id&&grand.epoch===0,"grandchild");
  op("undo");check(q,null);
  const after=op("undo").state;
  require(after.id===root.id&&after.epoch===4,"rollback");
  reject(op("query","child",{expected:root,text:q}));
  reject(op("undo"));
  check(q,"Mira Lake");check(q,"Rowan Sky","grandchild");
  for(let i=0;i<12;i++){
    const a="映湖"+(700+i),b="天工"+(410+i),c="意禾"+(201+i);
    const text="「"+a+"」的雇主的首席执行官是谁？";
    check(text,null);
    op("add","child",{group:[[a,"P108",b],[b,"P169",c]]});
    check(text,c,"child",[108,169]);
    check("Who is the CEO of the employer of "+a+"?",c,"child",[108,169]);
    check(zh,"宁知松");check(text,null,"sibling");
    op("undo");check(text,null);
  }
  for(let i=0;i<7;i++)op("drop","sibling",{index:0});
  require(check(q,null,"sibling").status==="inactive","empty");
  check(zh,null,"sibling");
  for(let i=0;i<7;i++)op("undo","sibling");
  check(zh,"宁知松","sibling");check(q,"Mira Lake","sibling");
  require(eq(versions.get("sibling"),{id:root.id,epoch:14}),"14 reversible moves");
  for(const group of [[],[["x","P0","y"]],[["x","P17","a"],["x","P17","b"]],
      [["Lumen Works","P169","Mira Lake"]]])reject(op("add","child",{group}));
  reject(op("drop","child",{index:true}));
  require(eq(versions.get("child"),{id:root.id,epoch:28}),"child unchanged");
  check(q,"Mira Lake");
  // JSON object API has no byte-stream duplicate-key case and cannot invoke two process-only bridges.
  const compatible=calls;
  require(compatible===146,"original fact-port cases");
  const roles=[
    ["作者","author",50],["开发者","developer",178],["雇主","employer",108],
    ["首席执行官","CEO",169],["总部","headquarters",159],["所在国","country",17],
    ["首都","capital",36],["国籍","citizenship",27],["货币","currency",38],
    ["官方语言","official language",37],["所在洲","continent",30]
  ];
  op("fork","parent",{name:"bilingual"});
  for(const [word,english,id] of roles){
    const a="Aster "+id,b="Orbit "+id,c="Leaf "+id;
    const [noun,second,r]=roles[id===108?3:2];
    const group=[[a,"P"+id,b],[b,"P"+r,c]];
    op("add","bilingual",{group});
    group[1][2]="tampered";
    check("「"+a+"」的"+word+"的"+noun+"是谁？",c,"bilingual",[id,r]);
    check("What is the "+second+" of the "+english+" of "+a+"?",c,"bilingual",[id,r]);
  }
  op("fork","parent",{name:"worlds"});
  const a=["花湾","P108","银岛"],b=["银岛","P169","滔海"];
  const question="「花湾」的雇主的首席执行官是谁？";
  for(const group of [[a],[b],[a,b,["外部","P17","长河"]]]){
    op("add","worlds",{group});
    check(question,null,"worlds");
  }
  op("add","worlds",{group:[a,b]});
  check(question,"滔海","worlds",[108,169]);
  op("undo","worlds");check(question,null,"worlds");
  op("fork","parent",{name:"boundary"});
  for(let k=0;k<32;k++){
    const z=op("add","boundary",{group:[["新"+k,"P50","岛"+k]]});
    require(z.state.epoch===k+1,"history");
  }
  reject(op("add","boundary",{group:[["new","P50","newer"]]}));
  for(let k=0;k<32;k++)op("undo","boundary");
  require(eq(versions.get("boundary"),{id:root.id,epoch:64}),"history restored");
  op("fork","parent",{name:"last"});
  reject(op("fork","parent",{name:"ninth"}));
  for(const opName of ["seed","cue","tracks"])reject(send({op:opName,input:{}}));
  for(const o of [null,{},[],{op:"state",lane:"parent",other:1},
     {op:"state",lane:"unknown"},{op:"query",lane:"parent",text:q,expected:null},
     {op:"query",lane:"parent",text:"x".repeat(1025)},{op:"query",lane:"parent",text:"x ".repeat(97)},
     {op:"query",lane:"parent",text:"a\nb"},{op:"drop",lane:"child",index:0}])reject(send(o));
  require(check("Arin Field ".repeat(9)+q,null,"parent").status==="budget","anchor budget");
  require(eq(op("state","parent").state,root),"parent preserved");
  const bad=clone(guard);
  bad.prior[0][2]=0;
  for(const image of [bad,{...guard,lex:"invalid"},{...guard,head:"A".repeat(10923)+"="},
                      {...guard,head:guard.head.slice(1)}]){
    let caught=false;
    try{makeOrgan(image)}catch{caught=true}
    require(caught,"invalid image");
  }
  const stats=inspectHead(guard,house);
  require(stats.min>.94&&stats.max<2&&stats.positive===509,"physical bounds");
  if(house!==undefined){
    const old=makeOrgan(house).dispatch({op:"query",lane:"parent",text:missing});
    require(old.answer==="Mira Lake"&&old.status==="hypothesis","control head");
    require(stats.changedSigns===260&&stats.changedColumns===34&&stats.outsideScope===0,"all F32 signs");
  }
  require(JSON.stringify(guard)===snapshot,"mutated caller image");
  return {compatible,initial,calls,rejected,newNames:12,bilingualPairs:roles.length,
          testedOriginal:house!==undefined,stats};
}
