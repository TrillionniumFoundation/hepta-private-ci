"use strict";
// Post-run upper bound for every path at every prefix, using only BigInt operations.
// Receipt units are 2^-64. This checker does not choose the forecasts.
const SCALE=1n<<64n,U=1n<<32n;
function need(x){if(!x)throw Error("integer certificate")}
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const sum=a=>a.reduce((s,x)=>s+x,0n);
function ceil(a,b){need(a>=0n&&b>0n);return (a+b-1n)/b}
const product=(a,b)=>ceil(a*b,SCALE);
const fac=[1n];
for(let i=1;i<=17;i++)fac.push(fac[i-1]*BigInt(i));
// e^x <= sum_{j=0}^16 x^j/j! + 8 |x|^17/17! on [-2,2].
const coeff=seq(17,i=>(fac[17]/fac[i])<<BigInt(64*(17-i)));
function expUpper(num){
    const a=num<0n?-num:num;
    need(a<=2n*SCALE);
    let f=0n;
    for(let i=16;i>=0;i--)f=f*num+coeff[i];
    return ceil((f+8n*a**17n)*SCALE,fac[17]<<1088n);
}
function upper(k,p,q,y){
    p=BigInt(p);q=BigInt(q);
    need(p>0n&&p<U&&q>0n&&q<U);
    if(k===0)return ceil((y?q:U-q)*SCALE,y?p:U-p);
    const t=y?U:0n;
    return expUpper(2n*((p-t)**2n-(q-t)**2n));
}
function certificate(){
    const state=seq(2,h=>seq(2,k=>seq(3,l=>({h,k,l,
        rows:seq(l===2?8:1,()=>l?[SCALE/4n,SCALE/4n,SCALE/4n,SCALE/4n]:[SCALE,0n,0n,0n])
    })))).flat(2);
    return (p,advice,panel)=>{
        const n=sum(panel.map(r=>BigInt(r[0])));need(n>0n);
        const by=seq(2,h=>seq(2,k=>seq(4,i=>seq(8,c=>{
            let v=0n;
            for(let j=c*4;j<c*4+4;j++)for(let y=0;y<2;y++){
                const weight=y?panel[j][h+1]:panel[j][0]-panel[j][h+1];
                need(Number.isSafeInteger(weight)&&weight>=0);
                if(weight)v+=BigInt(weight)*(upper(k,p[j][h],advice[i][j][h],y)-SCALE);
            }
            return v;
        }))));
        let bound=0n;
        for(const item of state){
            const {h,k,l}=item;
            let value=SCALE;
            for(let c=0;c<item.rows.length;c++){
                const updated=item.rows[c].map((m,i)=>{
                    // Unused addresses contribute the identity. Jensen is applied per factor.
                    const benefit=l===2?by[h][k][i][c]:sum(by[h][k][i]);
                    const factor=ceil(n*SCALE+benefit,n);
                    return product(m,factor);
                });
                const z=sum(updated);
                value=product(value,z);
                item.rows[c]=l?updated.map(m=>ceil(z+8n*m,12n)):updated;
            }
            bound+=ceil(value,l===0?8n:16n);
        }
        const denominator=SCALE.toString();
        return {upper:bound.toString(),denominator,withinOne:bound<=SCALE};
    };
}
module.exports={certificate,expUpper,upper};
