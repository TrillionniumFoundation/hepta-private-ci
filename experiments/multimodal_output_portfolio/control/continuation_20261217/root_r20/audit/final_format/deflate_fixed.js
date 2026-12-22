function deflateFixed(input){
 const out=[];let byte=0,bit=0;function put(v,n){for(let i=0;i<n;i++){byte|=((v>>>i)&1)<<bit;if(++bit===8){out.push(byte);byte=0;bit=0;}}}
 function code(v,n){for(let i=n-1;i>=0;i--)put((v>>>i)&1,1);}
 function sym(v){if(v<=143)code(48+v,8);else if(v<=255)code(400+v-144,9);else if(v<=279)code(v-256,7);else code(192+v-280,8);}
 const lb=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258],le=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0];
 const db=[1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577],de=[0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13];
 const head=new Int32Array(65536),prev=new Int32Array(input.length);head.fill(-1);prev.fill(-1);
 const hash=i=>((input[i]*251+input[i+1])*251+input[i+2])&65535;
 function add(i){if(i+2>=input.length)return;const h=hash(i);prev[i]=head[h];head[h]=i;}
 put(1,1);put(1,2);
 let i=0;while(i<input.length){let len=0,dist=0;if(i+2<input.length){let p=head[hash(i)],steps=0;while(p>=0&&i-p<=32768&&steps++<48){const max=Math.min(258,input.length-i);let k=0;while(k<max&&input[p+k]===input[i+k])k++;if(k>len&&k>=3){len=k;dist=i-p;if(k===max)break;}p=prev[p];}}
 if(len>=3){let a=lb.length-1;while(lb[a]>len)a--;sym(257+a);put(len-lb[a],le[a]);let d=db.length-1;while(db[d]>dist)d--;code(d,5);put(dist-db[d],de[d]);for(let j=0;j<len;j++)add(i+j);i+=len;}else{sym(input[i]);add(i);i++;}}
 sym(256);if(bit)out.push(byte);return new Uint8Array(out);
}
