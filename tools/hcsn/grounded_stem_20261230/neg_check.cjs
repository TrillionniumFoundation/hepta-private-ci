'use strict';
const {stats,gate,codes,guards}=require('./neg_gate.cjs');
const {check,init,plan}=require('./sv_form.cjs');
const {digest}=require('./gsm_edit.cjs');
function test(){
  let count=0;
  for(let n=1;n<=16;n++)for(let win=0;win<=n;win++)for(let loss=0;loss<=n-win;loss++){
    const vector=Array(win).fill(1).concat(Array(loss).fill(-1),Array(n-win-loss).fill(0));
    const s=new Map([[7,{n,win,loss}]]),t=new Map([[7,n],[0,2]]);
    const z=stats(s,t,1);
    let lo=n;
    for(let j=0;j<n;j++)for(let v=-1;v<=1;v++){
      const u=vector.slice();u[j]=v;
      lo=Math.min(lo,u.reduce((x,y)=>x+y,0));
    }
    check(z.miss===2&&Math.abs(z.one-lo+2)<1e-10,'one replacement');
    check(z.confidence<=z.plug+1e-10&&z.robust<=z.plug+1e-10,'ordering');count++;
  }
  const x=plan('12 red dots and 3 blue dots.','How many dots in all?');
  const y=plan('12 red dots and 3 blue dots.','How many more red than blue dots?');
  const w=init.map(r=>r.slice());
  w[x.row][x.col]=1;w[y.row][y.col]=0;
  const history=[...Array(64).fill([x,9]),...Array(64).fill([y,9])],q=[x,y,y];
  const a=gate([history],q,w),b=gate([history],q.slice().reverse(),w);
  check(digest(a.models)===digest(b.models)&&digest(a.pred)===digest(b.pred.reverse()),'permutation');
  for(const m of guards){
    check(a.report.accepted[m]===1&&a.report.active[m]===1&&!a.report.global[m],'local vs global');
    const j=codes.indexOf(m),i=codes.indexOf('global_'+m);
    check(a.pred[0][j]===9&&a.pred[0][i]===15&&a.pred[1][j]===9,'actions');
  }
  const dead=gate([[]],q,w);
  check(guards.every(m=>!dead.report.accepted[m]&&!dead.report.global[m]),'unsupported');
  const world=q.map((_,j)=>a.pred[j][codes.indexOf('one')]);
  const other=q.map((_,j)=>a.pred[j][codes.indexOf('base')]);
  const change=Y=>a.pred.reduce((s,line,j)=>s+Number(line[codes.indexOf('one')]===Y[j])-Number(line[0]===Y[j]),0);
  check(change(world)===1&&change(other)===-1,'unidentified');
  return {oneReplacementCases:count,globalStopped:guards.length,localAccepted:guards.length,
    indistinguishableNet:[change(world),change(other)]};
}
module.exports={test};
if(require.main===module)process.stdout.write(JSON.stringify(test())+'\n');
