// Construct an explicit policy for the null and evaluate that policy in chronological order.
// The verifier ignores every trajectory on exiting the grid, on either side.
#include <algorithm>
#include <cstdint>
#include <vector>

namespace {
using u64=std::uint64_t;
using u8=std::uint8_t;
using wide=__uint128_t;
constexpr u64 ONE=u64(1)<<62;
using State=std::vector<u64>;
using Work=std::vector<wide>;
using Policy=std::vector<u8>;

struct Model {
    int width,count;
    const std::int32_t* moves;
    const u64* kernel;

    // Fill value and policy from terminal continuation under a specified upper cap in quarters.
    void optimize(int cap,const State& next,State& value,Policy& out) const {
        for(int x=0;x<width;x++){
            wide score[12]={};
            for(int k=0;k<count;k++){
                const int y=x+moves[k];
                if(y<0 || y>=width) continue;
                for(int j=0;j<12;j++) score[j]+=wide(kernel[12*k+j])*next[y];
            }
            const int i=int(std::max_element(score,score+8)-score);
            const int j=int(std::max_element(score+8,score+12)-score);
            const bool mixed=score[j]>score[i];
            const int p=mixed?cap:0;
            const wide best=(4-p)*score[i]+p*score[j];
            const u64 candidate=u64(best>>64);
            if(candidate>value[x] || out[x]==255){
                value[x]=candidate;
                // 3 bits for non-F, 2 for F, 1 for mixed, 2 for the cap (2,3,4).
                out[x]=u8(i+8*(j-8)+32*int(mixed)+64*(cap-2));
            }
        }
    }

    // Route an action along its selected channel, preserving the next-period budget.
    bool send(const State& current,const Policy& actions,Work* target,int required,u64* counts) const {
        for(int x=0;x<width;x++){
            const u8 c=actions[x];
            const int cap=2+(c>>6);
            if(cap>4 || (required>0 && required!=cap)) return false;
            if(!current[x]) continue;
            counts[cap-2]++;
            const int i=c&7, j=8+((c>>3)&3), p=(c&32)?cap:0;
            Work& recipient=target[required==0?cap-2:0];
            // Product sum for all branches is at most 4 * 2^62 * 2^62 = 2^126.
            for(int k=0;k<count;k++){
                const int y=x+moves[k];
                if(y<0 || y>=width) continue;
                const wide weight=(4-p)*wide(kernel[12*k+i])+p*wide(kernel[12*k+j]);
                recipient[y]+=weight*current[x];
            }
        }
        return true;
    }
};

State collect(Work& w){
    State u(w.size());
    for(std::size_t i=0;i<w.size();i++){
        u[i]=u64(w[i]>>64);
        w[i]=0;
    }
    return u;
}
}

extern "C" int verify_pair(int n,int suffix,int radius,int threshold,int count,const std::int32_t* moves,
                             const u64* kernel,u8* tape,int bytes,u64* answer){
    if(!moves || !kernel || !tape || !answer || n<1 || n>2048 || suffix<0 || suffix>n || suffix%2 ||
       radius<1 || radius>8192 || threshold<-radius || threshold>radius || count<1 || count>64) return 0;
    const int width=2*radius+1;
    if(bytes!=width*(n+suffix)) return 0;
    for(int j=0;j<12;j++){
        wide total=0;
        for(int k=0;k<count;k++){
            if(moves[k]<=-width || moves[k]>=width) return 0;
            total+=kernel[k*12+j];
        }
        if(total>ONE) return 0;
    }
    const Model law{width,count,moves,kernel};
    State value(width);
    std::fill(value.begin()+radius,value.end(),ONE);
    std::vector<Policy> plans(n+suffix,Policy(width,255));
    const int prefix=n-suffix;
    for(int i=n+suffix-4;i>=prefix;i-=4){
        State best(width);
        for(int j=0;j<3;j++){
            State last(width);
            law.optimize(4-j,value,last,plans[i+1+j]);
            law.optimize(2+j,last,best,plans[i]);
        }
        value.swap(best);
    }
    for(int i=prefix-1;i>=0;i--){
        State next(width);
        law.optimize(3,value,next,plans[i]);
        value.swap(next);
    }
    answer[0]=value[radius-threshold];
    for(int i=0;i<n+suffix;i++) std::copy(plans[i].begin(),plans[i].end(),tape+width*i);
    State current(width);
    current[radius-threshold]=ONE;
    Work w[3]={Work(width),Work(width),Work(width)};
    for(int i=0;i<prefix;i++){
        if(!law.send(current,plans[i],w,3,answer+3)) return 0;
        current=collect(w[0]);
    }
    for(int i=prefix;i<n+suffix;i+=4){
        if(!law.send(current,plans[i],w,0,answer+6)) return 0;
        State partial[3]={collect(w[0]),collect(w[1]),collect(w[2])};
        for(int j=0;j<3;j++)
            if(!law.send(partial[j],plans[i+1+j],w,4-j,answer+9)) return 0;
        current=collect(w[0]);
    }
    wide event=0,total=0;
    for(int i=0;i<width;i++){
        total+=current[i];
        if(i>=radius) event+=current[i];
    }
    if(total>ONE) return 0;
    answer[1]=u64(event);
    answer[2]=u64(ONE-total);
    return 1;
}
