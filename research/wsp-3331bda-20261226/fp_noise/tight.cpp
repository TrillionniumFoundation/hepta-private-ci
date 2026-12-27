#include "bounds.cpp"

// A signed value function stays between the extrema of its terminal payments.
static void propagate(int id,const I* coeff,const I (*weights)[4],I* v) {
    int dt=id/3,d=id%3;
    I active=coeff[0],reset=coeff[1],right=coeff[2+d];
    I result[N]={};
    int last=448;
    while(last && weights[last][dt].hi<=1) --last;
    for(int side=0;side<2;side++) {
        bool up=side;
        Z a[N],b[N];
        for(int i=0;i<N;i++) a[i]=endpoint(v[i],up);
        Z lo=*std::min_element(a,a+N),hi=*std::max_element(a,a+N);
        if(lo==hi) {
            for(int i=0;i<N;i++) (up?result[i].hi:result[i].lo)=lo;
            continue;
        }
        auto cur=a;
        auto nxt=b;
        Wide sums[N]={};
        for(int n=0;n<=last;n++) {
            I w=weights[n][dt];
            for(int i=0;i<N;i++) sums[i]+=Wide(cur[i])*endpoint(w,up==(cur[i]>=0));
            if(n==last) break;
            for(int i=0;i<31;i++) {
                Z future=mix(cur[i?i-1:31],cur[i==30?32:i+1],right,up);
                nxt[i]=mix(cur[i],future,active,up);
            }
            for(int j=0;j<2;j++) {
                Wide sum=Wide(cur[30])*S;
                for(int k=0;k<30;k++) {
                    Z z=cur[k]-cur[k+1];
                    sum+=Wide(z)*endpoint(coeff[5+30*j+k],up==(z>=0));
                }
                Z landed=std::clamp(rounded(sum,up),lo,hi);
                nxt[31+j]=mix(cur[31+j],landed,reset,up);
            }
            std::swap(cur,nxt);
        }
        // Every skipped weight is at most one ulp, as is the residual infinite tail.
        Wide extra=Wide(std::max(std::abs(lo),std::abs(hi)))*(449-last);
        for(int i=0;i<N;i++)
            (up?result[i].hi:result[i].lo)=std::clamp(rounded(sums[i]+(up?extra:-extra),up),lo,hi);
    }
    std::copy(result,result+N,v);
}

struct Backward {
    const Table* tables;
    const I* coeff;
    const I (*weights)[4];
    const Z* schedule;
    const I (*emit)[2];

    I weighted(const I* features,I offset,bool sharp) const {
        I a[N]={},b[N]={};
        auto cur=a;
        auto next=b;
        int tick=int(schedule[6]),prior=int(schedule[7]);
        if(!features) for(int i=0;i<N;i++) cur[i]={S,S};
        for(int t=6;t>=0;t--) {
            if(features) {
                if(t==tick)
                    for(int i=0;i<N;i++) cur[i]=cur[i]+features[i]+(-offset);
                for(int k=0;k<3;k++) if(t==(k==2?6:std::min(6,tick+1+k))) {
                    for(int i=0;i<N;i++) {
                        int x=i==31?-16:(i==32?16:i-15);
                        for(int j=0;j<3;j++) if(x>8*(j-1)) cur[i]=cur[i]+features[33+3*k+j];
                    }
                }
            }
            if(!t) break;
            for(int i=0;i<N;i++) {
                bool pos=(i>15 && i<31) || i==32;
                cur[i]=product(cur[i],emit[t-1][pos]);
            }
            if(sharp) propagate(int(schedule[t-1]),coeff,weights,cur);
            else {
                expect(tables[schedule[t-1]],cur,next);
                std::swap(cur,next);
            }
        }
        return product(cur[15-prior]+cur[15+prior],I{S/2,S/2});
    }
};

extern "C" int refined(const Table* tables,const I (*w)[85],const I* b,
                        const I (*v)[48],const I* c,const Z* schedule,const I* pub,
                        const I (*emit)[2],const Z* center,I* scores,const I* coeff,
                        const I (*weights)[4],int sharp_pre) {
    Backward calc{tables,coeff,weights,schedule,emit};
    I den=calc.weighted(nullptr,{0,0},true);
    if(den.lo<S/65536) return 0;
    I linear[H],base[H];
    for(int j=0;j<H;j++) {
        I z=b[j]+I{center[j],center[j]};
        for(int k=0;k<43;k++) z=z+product(w[j][k],pub[k]);
        I range=z+ratio(calc.weighted(w[j]+43,{center[j],center[j]},sharp_pre),den,64*S);
        assert(range.lo<=range.hi);
        Z m=(range.lo+range.hi)/2;
        Z radius=std::max(range.hi-m,m-range.lo);
        if(radius>S/2 || std::abs(m)>16*S) {
            linear[j]={0,0};
            base[j]={tanh_bound(range.lo,false),tanh_bound(range.hi,true)};
        } else {
            I value{tanh_bound(m,false),tanh_bound(m,true)};
            linear[j]=I{S,S}+(-product(value,value));
            Z remainder=Z((Wide(radius)*radius+2*S-1)/(2*S)); // |tanh''| <= 1
            base[j]=value+product(linear[j],z+I{-m,-m})+I{-remainder,remainder};
        }
    }
    I out[4];
    for(int r=0;r<4;r++) {
        I constant=c[r],offset{0,0},features[42]={};
        for(int j=0;j<H;j++) {
            constant=constant+product(v[r][j],base[j]);
            I a=product(v[r][j],linear[j]);
            offset=offset+product(a,{center[j],center[j]});
            for(int i=0;i<42;i++) features[i]=features[i]+product(a,w[j][43+i]);
        }
        I value=calc.weighted(features,offset,true);
        out[r]=constant+ratio(value,den,512*S);
    }
    scores[0]={0,0};
    for(int j=0;j<3;j++) scores[j+1]=out[j];
    I logit=product(out[3],{S/2,S/2});
    scores[5]={tanh_bound(logit.lo,false),tanh_bound(logit.hi,true)};
    scores[4]=-scores[5];
    return 1;
}
