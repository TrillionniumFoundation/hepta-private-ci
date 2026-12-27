// Included in the integer verifier after its global definitions.
// All multipliers of the hidden coordinate projection are proposals only.
// A successful upper bound must be valid for any such proposal.
I basis[L][86],k0;
I midgrad[L],bounderr[L];
constexpr int TRIALS=96;

inline Z projected(I *p,I *m,I *d,Z origin,I *direction){
    Z outside=0;
    for(int j=0;j<L;j++){
        outside-=2*prod(p[j],m[j]);
        outside+=2*prod(mag(midgrad[j]-p[j])+bounderr[j],d[j]);
    }
    // k0<=6. Store highest k0 inactive gains in units of U^2.
    I maxerr=0;
    for(int j=0;j<L;j++)maxerr+=mag(p[j]);
    maxerr=1+(maxerr+U-1)/U;
    Z fee=prod(penalty,U),free=Z(k0)*fee;
    Z deals[6]={};int stored[6]={};
    int slots_used=0;
    Z gradient[L]={};
    for(int a=0;a<86;a++){
        Z s=0;
        for(int j=0;j<L;j++)s+=prod(basis[j][a],p[j]);
        I q=down(s);
        Z impact=sq(mag(q)+maxerr);
        if(impact>=fee){
            free+=impact-fee;
            slots_used++;
            for(int j=0;j<L;j++)gradient[j]+=prod(basis[j][a],q);
        }else if(slots_used<k0){
            int id=a;for(int j=0;j<k0;j++)if(impact>deals[j]){swap(impact,deals[j]);swap(id,stored[j]);}
        }
    }
    for(int j=0;j<k0-slots_used;j++){
        free-=fee-deals[j];
        int a=stored[j];
        Z total=0;
        for(int w=0;w<L;w++)total+=prod(basis[w][a],p[w]);
        for(int w=0;w<L;w++)gradient[w]+=prod(basis[w][a],down(total));
    }
    for(int j=0;j<L;j++)direction[j]=m[j]-down(gradient[j]);
    return origin+outside+free;
}

inline bool cut(I *m,I *d,Z origin,int level,I *point){
    
    I p[L],direction[L];

    int reps=level<12?1:level<20?3:level<40?7:level<50?16:level<70?40:TRIALS;
    Z lowest=Z(1)<<120;
    for(int j=0;j<L;j++)p[j]=clamp(midgrad[j],m[j]-d[j],m[j]+d[j]);
    for(int it=0;it<reps;it++){
        for(int j=0;j<L;j++)p[j]=clamp(p[j],-2*U,2*U);
        Z gap=projected(p,m,d,origin,direction);
        if(gap<=0)return true;
        if(gap<lowest){
            lowest=gap;
            for(int j=0;j<L;j++)point[j]=p[j];
        }
        if(it<12){
            int h=it<5?1:2;
            for(int j=0;j<L;j++){
                I shift=p[j]+direction[j]/h-midgrad[j];
                p[j]=midgrad[j]+shift-clamp(shift,-d[j]/h,d[j]/h);
            }
            continue;
        }
        Z n=0;
        for(int j=0;j<L;j++){
            if(p[j]>midgrad[j])direction[j]-=d[j];
            if(p[j]<midgrad[j])direction[j]+=d[j];
            n+=sq(direction[j]);
        }
        if(!n)break;
        I units=I((min(gap*17,n*30)<<16)/(n*20));
        for(int j=0;j<L;j++)p[j]+=I(prod(direction[j],units)>>16);
    }
    return false;
}

