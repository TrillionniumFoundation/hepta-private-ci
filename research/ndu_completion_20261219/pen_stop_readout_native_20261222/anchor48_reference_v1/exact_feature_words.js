// Exact retained-word extraction; no model, fit, exponential or logarithm call.
function divide8word(w){
 if(!Number.isInteger(w)||w<0||w>0xffffffff)throw Error("F32 word");
 const sign=w>>>31,ex=(w>>>23)&255,frac=w&0x7fffff;if(ex===255)throw Error("nonfinite source feature");
 if(ex>=4)return (sign*0x80000000+(ex-3)*0x800000+frac)>>>0;
 const m=ex===0?frac:0x800000+frac,shift=ex===0?3:4-ex,den=2**shift,base=Math.floor(m/den),rem=m-base*den;
 const rounded=base+(rem*2>den||(rem*2===den&&base%2===1)?1:0);
 return (sign*0x80000000+rounded)>>>0;
}
