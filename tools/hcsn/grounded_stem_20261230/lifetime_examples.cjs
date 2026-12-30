function checkExamples(P,M,lab){
    const need=(v,m)=>{if(!v)throw Error(m)};
    let histories=0,labels=0,mx=-1e6;
    const events=[0,1,2,3,4,5,6,7].flatMap(c=>[0,1,3].map(k=>({c,past:c,x:+(k>0),y:+(k>=3)})));
    function step(s,loss,k){
        if(!k)return;
        for(const r of events){
            const z=M.close(s,[r]),joint=z.loss.at(-1)+loss;
            const regret=joint-Math.min(...z.state.cost);
            need(regret<=Math.log(8)+1e-10 && joint<=M.capital(z.state.cost)+1e-10,"bound");
            mx=Math.max(mx,regret);histories++;
            step(z.state,joint,k-1);
        }
    }
    step(M.blank(),0,3);
    const parent=M.blank(),old=JSON.stringify(parent);
    for(let a=0;a<events.length;a++)for(let b=0;b<events.length;b++){
        const z=M.close(parent,[events[a],events[b]]);
        need(z.loss.at(-1)<=M.capital(z.state.cost)+1e-10,"delayed");
        need(JSON.stringify(z.state)===JSON.stringify(M.close(parent,[events[b],events[a]]).state),"permutation");
        labels++;
    }
    let rejected=0;
    for(const e of [{x:1,y:2,c:0,past:0},{x:0,y:1,c:0,past:0},{x:1,y:1,c:8,past:0},{x:1,y:0,c:0,past:-1}]){
        try{M.close(parent,[events[0],e])}catch{rejected++}
    }
    need(rejected===4&&JSON.stringify(parent)===old,"transaction");
    const macro=Math.log(.99/.5);
    return {histories,maximum:mx,delayed:labels,rejected,
        fixedPair:{length:100,macroExcess:macro,sumExcess:100*macro,budget:Math.log(2)}};
}
if(typeof module!=="undefined")module.exports=checkExamples;
