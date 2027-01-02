function checkTemporalLogTauV3V4() {
  const started=Date.now(),M=1n<<64n,F=1n<<37n,T=86400000000n,U64=(1n<<64n)-1n;
  const abs=x=>x<0n?-x:x;
  const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){const z=a%b;a=b;b=z;}return a;};
  class Q {
    constructor(n,d=1n){if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);this.n=n/g;this.d=d/g;}
    add(v){v=R(v);return new Q(this.n*v.d+v.n*this.d,this.d*v.d);}
    sub(v){v=R(v);return new Q(this.n*v.d-v.n*this.d,this.d*v.d);}
    mul(v){v=R(v);return new Q(this.n*v.n,this.d*v.d);}
    neg(){return new Q(-this.n,this.d);}
    abs(){return new Q(abs(this.n),this.d);}
    eq(v){v=R(v);return this.n===v.n&&this.d===v.d;}
    le(v){v=R(v);return this.n*v.d<=v.n*this.d;}
    toJSON(){return{numerator:String(this.n),denominator:String(this.d)};}
  }
  const R=x=>x instanceof Q?x:new Q(BigInt(x));
  const ok=(v,msg)=>{if(!v)throw Error(msg);};
  const ceil=(n,d)=>{ok(n>=0n&&d>0n,"ceil domain");return(n+d-1n)/d;};
  const bits=n=>abs(n)===0n?0:abs(n).toString(2).length;
  const direct=(s,d,t,h)=>(t*s+h*d)/(t+h);
  const safe=(s,d,t,h)=>{const den=t+h,n=t*(s-d),q=n/den,rem=n%den,b=d+q;return b>0n&&rem<0n?b-1n:b<0n&&rem>0n?b+1n:b;};
  const v3=(s,g,sn,t,h)=>t*(g+s-sn)/(t+h);
  const v4=(s,g,sn,t,h)=>safe(s+g,sn,t,h)-sn;
  const divide=(n,d,width)=>{let q=0n,r=0n;for(let i=width-1;i>=0;i--){r=2n*r+((n>>BigInt(i))&1n);q*=2n;if(r>=d){r-=d;q++;}ok(r<d,"remainder invariant");}return{q,r};};
  const counts={toy_steps:0,full_scale_steps:0,v4_joint_steps:0,division_checks:0,history_transitions:0,closed_oracle_prefixes:0};
  let roundDiff=null,bad102=null,maxN3=0n,maxN4=0n;
  for(let m=1n;m<=4n;m++)for(const t of [1n,2n,7n,16n])for(const h of [1n,2n,3n,31n]){
    for(let s=-m;s<=m;s++)for(let d=-m;d<=m;d++)for(let g=-4n*m;g<=4n*m;g++){
      const sn=direct(s,d,t,h),g3=v3(s,g,sn,t,h);
      ok(sn===safe(s,d,t,h)&&abs(sn)<=m,"state exact/closure");
      ok(abs(g3)<=4n*m,"v3 wide closure");
      if(abs(g)<=2n*m)ok(abs(g3)<=2n*m,"tighter independent v3 coordinate closure");
      if(abs(s+g)<=m){
        const g4=v4(s,g,sn,t,h),hn=sn+g4;
        ok(hn===direct(s+g,sn,t,h)&&abs(hn)<=m&&abs(g4)<=2n*m,"v4 joint closure");
        ok(abs(sn+g3)<=m,"v3 reachable joint closure");
        if(roundDiff===null&&g3!==g4)roundDiff={kind:"integer toy domain; scale-independent rounding distinction",M:String(m),tau:String(t),h:String(h),S:String(s),D:String(d),G:String(g),S_next:String(sn),G_direct_trunc:String(g3),G_H_filter:String(g4),old_H:String(s+g),H_direct_update:String(sn+g3),H_whole_value_filter:String(hn)};
      }
      counts.toy_steps++;
    }
  }
  for(const t of [1n,2n,7n,1024n,1n<<32n,T-1n,T]){
    const gaps=[...new Set([1n,2n,3n,t,t+1n,1n<<32n,U64-1n,U64].map(String))].map(BigInt);
    for(const h of gaps)for(const s of [-M,-M+1n,-F,-1n,0n,1n,F,M-1n,M]){
      for(const d of [-M,-F,0n,F,M])for(const g of [-4n*M,-2n*M,-M,-1n,0n,1n,M,2n*M,4n*M]){
        const den=t+h,sn=direct(s,d,t,h),g3=v3(s,g,sn,t,h),n3=t*(g+s-sn),ns=t*(s-d);
        ok(sn===safe(s,d,t,h),"full-scale original safe algebra");
        ok(abs(sn)<=M&&abs(g3)<=4n*M,"full-scale v3 closure");
        ok(abs(n3)<=6n*t*M&&abs(n3)<(1n<<103n),"v3 103-bit numerator");
        ok(abs(ns)<=2n*t*M&&abs(ns)<(1n<<102n),"state 102-bit numerator");
        ok(den>0n&&den<(1n<<65n),"65-bit denominator");
        if(abs(n3)>maxN3)maxN3=abs(n3);
        if(counts.full_scale_steps%37===0||bits(n3)===103){
          const z=divide(abs(n3),den,103);ok(z.q===abs(n3)/den&&z.r===abs(n3)%den,"103-bit exact divider");counts.division_checks++;
        }
        if(!bad102&&bits(n3)===103){
          const z=divide(abs(n3),den,102);
          ok(z.q!==abs(n3)/den||z.r!==abs(n3)%den,"102-bit truncation must differ");
          bad102={tau:String(t),h:String(h),S:String(s),D:String(d),G:String(g),S_next:String(sn),numerator:String(n3),numerator_bits:bits(n3),denominator:String(den),wrong_abs_quotient_102:String(z.q),correct_abs_quotient:String(abs(n3)/den),correct_G_next:String(g3),joint_domain_valid:abs(s+g)<=M};
        }
        if(abs(g)<=2n*M&&abs(s+g)<=M){
          const g4=v4(s,g,sn,t,h),hn=sn+g4,n4=t*(s+g-sn);
          ok(hn===direct(s+g,sn,t,h)&&abs(hn)<=M&&abs(g4)<=2n*M,"full-scale v4 joint closure");
          ok(abs(n4)<=2n*t*M&&abs(n4)<(1n<<102n),"v4 102-bit numerator");
          if(abs(n4)>maxN4)maxN4=abs(n4);
          if(counts.v4_joint_steps%31===0){const z=divide(abs(n4),den,102);ok(z.q===abs(n4)/den&&z.r===abs(n4)%den,"v4 divider");counts.division_checks++;}
          counts.v4_joint_steps++;
        }
        counts.full_scale_steps++;
      }
    }
  }
  const closed=(ds,hs,t)=>{
    let y=R(0),g=R(0),prod=R(1),score=R(0);
    for(let j=ds.length-1;j>=1;j--){
      const a=new Q(t,t+hs[j-1]),b=R(1).sub(a),w=b.mul(prod);
      y=y.add(w.mul(ds[j]));g=g.add(w.mul(score.sub(a)).mul(ds[j]));
      prod=prod.mul(a);score=score.add(b);
    }
    return{y:y.add(prod.mul(ds[0])),g:g.add(prod.mul(score).mul(ds[0]))};
  };
  const historyResults=[],realRoundDiff=[];
  for(const t of [1n,2n,7n,1000n,1n<<32n,T])for(let mode=0;mode<6;mode++){
    const length=mode===5?2:20,ds=[],hs=[];
    for(let i=0;i<length;i++){
      const options=mode===0?[M]:mode===1?[M,-M]:mode===2?(i<6?[M]:[-M]):mode===3?[0n,F,-F,F,0n]:mode===4?[-M,-M+F,-M,0n]:[0n,F];
      ds.push(options[i%options.length]);if(i)hs.push(mode===5?U64-1n:mode===2?1n:[1n,2n,t,t+1n,31n][(i-1)%5]);
    }
    let s=ds[0],g3=0n,g4=0n,y=R(s),e=R(0),B=R(0),C=R(0),BI=0n,CI=0n,time=1n;
    let maxE3=R(0),maxE4=R(0);
    for(let k=0;k<length;k++){
      if(k){
        const h=hs[k-1],d=ds[k],a=new Q(t,t+h),b=R(1).sub(a),da=new Q(h,(t+h)*(t+h));
        const sn=safe(s,d,t,h),g3n=v3(s,g3,sn,t,h),g4n=v4(s,g4,sn,t,h);
        const yn=a.mul(y).add(b.mul(d)),en=a.mul(e).add(da.mul(y.sub(d))),gam=en.mul(t);
        ok(gam.eq(a.mul(e.mul(t).add(y).sub(yn))),"shadow log-tau identity");
        const eta=R(sn).sub(a.mul(s).add(b.mul(d)));
        const xi3=R(g3n).sub(a.mul(g3+s-sn));
        const xi4=R(sn+g4n).sub(a.mul(s+g4).add(b.mul(sn)));
        const delta=R(s).sub(y),gamma3=R(g3).sub(e.mul(t)),gamma4=R(g4).sub(e.mul(t));
        for(const z of [eta,xi3,xi4])ok(z.abs().le(1n)&&!z.abs().eq(1n),"strict truncation error");
        ok(R(sn).sub(yn).eq(a.mul(delta).add(eta)),"state error identity");
        for(const [gn,gamma,xi] of [[g3n,gamma3,xi3],[g4n,gamma4,xi4]])
          ok(R(gn).sub(gam).eq(a.mul(gamma).add(a.mul(b).mul(delta)).sub(a.mul(eta)).add(xi)),"response error identity");
        const Bn=a.mul(B).add(1n),Cn=a.mul(C).add(a.mul(b).mul(B)).add(a).add(1n);
        ok(R(sn).sub(yn).abs().le(Bn),"state outward bound");
        for(const gn of [g3n,g4n])ok(R(gn).sub(gam).abs().le(Cn),"response outward bound");
        ok(Bn.le(t+1n)&&Cn.le(3n*t+1n)&&Bn.le(BigInt(k))&&Cn.le(2n*BigInt(k)),"uniform and finite-prefix bounds");
        const BIn=ceil(t*BI,t+h)+1n,u=ceil(h*BI,t+h),CIn=ceil(t*(CI+u+1n),t+h)+1n;
        ok(BIn<=t+1n&&CIn<=3n*t+1n,"integer radius invariant");
        for(const gn of [g3n,g4n])ok(R(gn).sub(gam).abs().le(CIn),"integer outward response radius");
        ok(R(sn).sub(yn).abs().le(BIn),"integer outward state radius");
        ok(abs(sn+g3n)<=M&&abs(sn+g4n)<=M&&abs(g3n)<=2n*M&&abs(g4n)<=2n*M,"reachable joint invariants");
        if(g3===g4&&g3n!==g4n&&realRoundDiff.length<3)realRoundDiff.push({tau:String(t),h:String(h),mode,transition:k,old_S:String(s),old_G:String(g3),D:String(d),S_next:String(sn),G_v3:String(g3n),G_v4:String(g4n)});
        const E3=R(g3n).sub(gam).abs(),E4=R(g4n).sub(gam).abs();
        if(!E3.le(maxE3))maxE3=E3;if(!E4.le(maxE4))maxE4=E4;
        s=sn;g3=g3n;g4=g4n;y=yn;e=en;B=Bn;C=Cn;BI=BIn;CI=CIn;time+=h;
        ok(time<=U64,"complete history clock domain");
        counts.history_transitions++;
      }
      const oracle=closed(ds.slice(0,k+1),hs.slice(0,k),t);
      ok(oracle.y.eq(y)&&oracle.g.eq(e.mul(t)),"independent closed product oracle");
      counts.closed_oracle_prefixes++;
    }
    historyResults.push({tau:String(t),mode,events:length,final_S:String(s),final_G_v3:String(g3),final_G_v4:String(g4),max_error_v3_q61:maxE3,max_error_v4_q61:maxE4});
  }
  const sn=direct(0n,F,T,1n),plateau={tau:String(T),h:"1",S:"0",G:"0",D:String(F),S_next:String(sn),G_v3:String(v3(0n,0n,sn,T,1n)),G_v4:String(v4(0n,0n,sn,T,1n)),shadow_Y:new Q(F,T+1n),shadow_G:new Q(-F*T,(T+1n)*(T+1n)),wrong_D_plus_truncated_term:String(F+T*(0n-F)/(T+1n))};
  ok(bad102&&roundDiff&&realRoundDiff.length>0,"counterexamples present");
  return{schema:"hepta-log-tau-q61-independent-v3-v4-check-v1",execution:"JavaScript BigInt exact integer and reduced rational arithmetic; functions.exec",started_unix_ms:started,elapsed_ms:Date.now()-started,python_executed:false,native_calls:0,rust_tests:0,old_R1_experiments:0,counts,all_checks_passed:true,analytic_caps:{M:String(M),F:String(F),max_tau:String(T),max_h:String(U64),v3_max_numerator:String(6n*T*M),v3_bits:bits(6n*T*M),v4_max_numerator:String(2n*T*M),v4_bits:bits(2n*T*M),max_denominator:String(T+U64),denominator_bits:bits(T+U64),state_radius_q61:String(T+1n),response_radius_q61:String(3n*T+1n)},observed_max_n3:String(maxN3),observed_max_n4:String(maxN4),counterexample_102:bad102,rounding_difference_toy:roundDiff,rounding_difference_real_prefix:realRoundDiff,plateau,history_results:historyResults,limits:"Finite checking supports the proof; no native ABI, HIA division execution, measured cost, checkpoint qualification or production integration is claimed."};
}
