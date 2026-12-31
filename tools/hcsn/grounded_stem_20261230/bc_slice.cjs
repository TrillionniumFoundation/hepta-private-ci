'use strict';
// Descriptive grouping after the pre-registered result. Never reselect a method.
const {parse}=require('./bc_parse.cjs');
const {groups}=require('./bc_weights.json');
const {parse:rows}=require('./bc_strip.cjs');
const {label,run}=require('./bc_score.cjs');
const {check}=require('./sv_form.cjs');
function group(o){
  if(!o)return 'unparsed';
  if(o.kind==='count')return 'class_'+(groups[o.target]??'other');
  if(o.options.length===2)return 'binary';
  if(/\bhow many\b/.test(o.q))return /\bremove\b/.test(o.q)?'count_removal':'count_other';
  if(/\b(?:farthest|furthest|closest|nearest)\b/.test(o.q))return 'distance';
  if(/\b(?:left|right)\s+of\b/.test(o.q))return 'neighbor';
  return 'other';
}
function main(a,b,p,c,...history){
  const r=run(a,b,p,c,...history),items=JSON.parse(p).items;
  return [a,b].map((raw,d)=>{
    const bins={};
    for(const [j,example] of rows(raw).entries()){
      const g=group(parse(example.input));
      const v=bins[g]??={n:0,naive:0,typed:0,strict:0,skip:0,strictSkip:0};
      const t=items[250*d+j].out,y=label(example.target,d);
      v.n++;v.naive+=t[0]===y;v.typed+=t[1]===y;v.strict+=t[2]===y;
      v.skip+=t[1]===null;v.strictSkip+=t[2]===null;
    }
    check(Object.values(bins).reduce((s,x)=>s+x.typed,0)===r.panels[d].table.typed.correct,'bind');
    return bins;
  });
}
module.exports={main};
if(require.main===module){
  const fs=require('node:fs');
  process.stdout.write(JSON.stringify(main(...process.argv.slice(2).map(f=>fs.readFileSync(f,'utf8'))))+'\n');
}
