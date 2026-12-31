"use strict";
// Metadata only. Do not copy paths, speaker IDs or input recordings to the model.
const WORDS=["zero","one","two","three","four","five","six","seven","eight","nine","cancel","no","stop","undo","yes","forward","digit","backward"];
const CSV={
    train:"7815568647666a52f0788cf9afe0215e680caee07e981d3fdf5c2bae023355e7",
    val:"a09fe054d420050a3ea1d90bda7477f3ce599f9830d960542f98bee3de8c513c",
    test:"d1d401e2c99240ca254796e07fda9fdc948cf46ee98bf842972dbb12e7c28144"
};
const TREES={
    "zero": "c21203b783d2d4433566b5de94ff0c59d1ee7814",
    "one": "37ec1a3c44426fdb3d9ba1b25c2c57e66cef1a00",
    "two": "4c6d0d77afebe5e0003d966297d45d93f7c27d68",
    "three": "a5a667c5084ca8fbfc3e7d75eecea097f671142e",
    "four": "9891c4cfaf29021b07eb290cf87247b6f8561dc9",
    "five": "86008eb2101a7e828c6f32be719d81e7ce839b19",
    "six": "2a00e9a955babeaf57fd06add114f63fffee2d59",
    "seven": "f510eaf9ec002f5529a1c8c5db0c29694885d34a",
    "eight": "7f94ea84bdf3bffdee436f31811e5e31b88da71b",
    "nine": "acffd113346546c0b428858f5f0b66e33bdf5a33",
    "cancel": "df02f9223fe6ea0795f05e16dd7a55eda9ecb74a",
    "no": "2541e51e7f39113bd8ef3d2b6bbc97ba5eda7982",
    "stop": "84ebaf67d654746494805b95a57d55f13bc306eb",
    "undo": "e3659b1b4e01081f8b239d55c0d8d034358c0075",
    "yes": "c6f913926de1d7cc0563721d37a183950d7bf959",
    "forward": "b9081caecd8ec7695c756d34685a2e24e49b8a19",
    "digit": "c6fe5b1bd72e229c558fc29e0960c2eb14f824b1",
    "backward": "c5bb798c22513a3a61bfd2b10b10b1520f4bfc06"
};
function check(b,why){if(!b)throw Error(why)}
function select(csv,byWord,old,previous,sha){
    check(sha(previous)==="5f10e85659ee1cb36b17c71e104d4a70367748697372bdae62c9d2ccc7558d0a","old templates");
    const corpus=new Set();
    check(sha(old)==="68b22abc9596d4f9c4a77283fb65e5e93088a5967fe7aa5709edb9577c165942","reference");
    const indices={},all=new Set(),members=new Map(),entries=new Map();
    for(const word of WORDS){
        const t=byWord[word];
        check(!t.truncated&&t.sha===TREES[word]&&t.tree.length===300,"tree");
        for(const file of t.tree){
            check(file.size===32044&&file.type==="blob","recording");
            entries.set("dataset/"+word+"/"+file.path,file.sha);
        }
    }
    for(const split of ["train","val","test"]){
        check(sha(csv[split])===CSV[split],"CSV");
        const lines=csv[split].trimEnd().split(/\r?\n/);
        check(lines.shift()==="file,class","header");
        const speakers=new Set();
        for(const line of lines){
            const found=/^(dataset\/([a-z ]+)\/(\d{8})_NO_(\d\d)\.wav),\2$/.exec(line);
            check(found,"record");
            const [,path,word,person,take]=found;
            corpus.add(word);
            check(!all.has(path)&&+take>=1&&+take<=10,"duplicate row");
            all.add(path);
            speakers.add(person);
            if(!members.has(person))members.set(person,new Map());
            if(WORDS.includes(word)){
                check(entries.has(path),"membership");
                members.get(person).set(word+"-"+(+take),entries.get(path));
            }
        }
        check(speakers.size===(split==="train"?18:6)&&lines.length===400*speakers.size,"split");
        indices[split]=[...speakers].map(x=>[sha("sayroute.v1/group/"+x),x]).sort().map(x=>x[1]);
    }
    check(all.size===12000&&members.size===30&&[...members.values()].every(x=>x.size===180),"partition");
    const ref=JSON.parse(old),calibration=[],exam=[];
    const teachers=indices.train.slice(0,6);
    function add(list,person,identity,code,take,kind){
        const id=members.get(identity).get(WORDS[code]+"-"+take);
        list.push({kind,group:person,label:kind==="cal"||kind==="digit"?code:null,sha:id,size:32044});
    }
    for(const [j,i] of [[0,10],[10,14]])teachers.forEach((g,p)=>{
        for(let k=j;k<i;k++)for(const t of [2,7])add(calibration,p,g,k,t,"cal");
    });
    const used=new Set(WORDS.slice(0,14).concat(["ok","left","rotate","down"]));
    const next=Array.from(corpus).filter(w=>!used.has(w))
        .map(w=>[sha("saymargin.v1/word/"+w),w]).sort().map(v=>v[1]);
    check(corpus.size===40&&next.length===22&&JSON.stringify(next.slice(0,4))===JSON.stringify(WORDS.slice(14)),"novel words");
    const frozen=JSON.parse(previous);
    check(JSON.stringify(calibration)===JSON.stringify(frozen.calibration),"fixed reference set");
    const prior=new Set(ref.rows.concat(frozen.exam,calibration).map(r=>r.sha));
    check(prior.size===430,"historical objects");
    const test=indices.train.slice(6);
    check(test.length===12&&teachers.every(g=>!test.includes(g)),"speaker holdout");
    test.forEach((g,p)=>{
        for(let k=0;k<18;k++)add(exam,p+18,g,k,4,k<10?"digit":k<14?"known":"novel");
    });
    check(exam.length===216&&new Set(exam.map(r=>r.sha)).size===216&&exam.every(r=>!prior.has(r.sha)),"no reused object");
    return {schema:"saymargin.1",repo:ref.repo,ref:ref.ref,order:"saymargin.v1/test/",
            templates:sha(previous),words:WORDS,exam};
}
if(typeof module!=="undefined"&&require.main===module){
    const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
    const read=k=>fs.readFileSync(path.join(process.argv[2],k),"utf8");
    const trees=Object.fromEntries(WORDS.map(w=>[w,JSON.parse(read(w+".json"))]));
    const csv=Object.fromEntries(Object.keys(CSV).map(s=>[s,read(s+".csv")]));
    const old=fs.readFileSync(path.join(__dirname,"sayroute_panel.json"),"utf8");
    const sha=x=>crypto.createHash("sha256").update(x).digest("hex");
    const previous=fs.readFileSync(path.join(__dirname,"saycomp_panel.json"),"utf8");
    console.log(JSON.stringify(select(csv,trees,old,previous,sha)));
}
