const el=id=>document.getElementById(id);
const select=el("row");
let mask=511;
function fmt(x){return x>0?"+"+x:String(x).replace("-","−")}
function show(){
  const {known,transfer,count,w}=program(mask);
  el("seen").textContent=fmt(known);
  el("fresh").textContent=fmt(transfer);
  el("weight").textContent=count;
  el("active").textContent=count/22+" / 9 项";
  el("seenGain").textContent=fmt(known-180);
  el("freshGain").textContent=fmt(transfer+307);
  el("bar1").style.width=((known-180)*100/42)+"%";
  el("bar2").style.width=(-(transfer+307)*100/83)+"%";
  el("eval").textContent=transfer< -307?"新来源净分下降，保留父版":mask?"新来源持平，没有晋升证据":"已恢复父版";
  const selected=+select.value;
  DATA.patches.forEach((p,i)=>{
    el("edit"+i).checked=Boolean((mask>>i)&1);
    el("slot"+i).setAttribute("aria-current",i===selected?"true":"false");
  });
  const p=DATA.patches[selected],i=p.i,j=p.j;
  const res=task(w,i,j,el("a").value,el("b").value);
  el("op").textContent=zh[res.key];
  el("answer").textContent=!res.valid?"限 1 至 31 位非负整数，请去掉前导零":res.result?res.result.answer:res.key==='stop'?"不发出数值":"不能整除或除数为零";
  el("steps").textContent=res.result?"成功执行 "+res.result.steps+" 次数位读出":"未产生完整答案";
  el("delta").textContent="源 "+i+"，问码 "+j+"。此项在新题命中 "+p.n+" 道。单独开启时答对 "+p.ok+" 道，答错 "+p.bad+" 道。";
  res.z.forEach((v,k)=>{
    const target=el('v'+k);target.textContent=(v>0?"+":"")+v.toFixed(5);
    target.className=v>0?'positive':'';
  });
}
DATA.patches.forEach((p,k)=>{
  const opt=document.createElement('option');
  opt.value=String(k);opt.textContent="源 "+p.i+" · 问码 "+p.j+"　"+zh[p.before]+" → "+zh[p.after];select.append(opt);
  const r=document.createElement('tr');r.id='slot'+k;
  const first=document.createElement('td'),check=document.createElement('input');
  check.type='checkbox';check.id='edit'+k;check.setAttribute('aria-label','切换源 '+p.i+' 问码 '+p.j);
  check.addEventListener('change',()=>{mask^=1<<k;select.value=String(k);show()});first.append(check);r.append(first);
  const cell=document.createElement('td'),button=document.createElement('button');
  button.textContent=p.i+" / "+p.j;button.className="address";
  button.addEventListener('click',()=>{select.value=String(k);show()});cell.append(button);r.append(cell);
  for(const text of [zh[p.before]+" → "+zh[p.after],fmt(p.old),fmt(p.fresh)]){
    const td=document.createElement('td');td.textContent=text;r.append(td);
  }
  el('list').append(r);
});
select.value="0";
for(const k of ['row','a','b'])el(k).addEventListener('input',show);
el("off").addEventListener("click",()=>{mask=0;show()});
el("on").addEventListener("click",()=>{mask=511;show()});
show();
