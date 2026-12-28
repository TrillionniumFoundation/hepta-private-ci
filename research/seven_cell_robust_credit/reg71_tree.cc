// Traverse each distinct prefix once. Arithmetic leaves are the three sealed HIA exports.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>

namespace {
using Word=std::uint64_t;
using Row=std::array<Word,16>;
using Scores=std::array<Word,6>;
constexpr Word U=65536;
constexpr Word W=1ULL<<28;
constexpr Word CAP=2*W;

using Mean=Word(*)(Word,Word);
using Step=Word(*)(Word,Word,Word,Word);
using Share=Word(*)(Word,Word);

Row reset() {
    Row w{};
    w.fill(W/16);
    return w;
}

struct Check {
    Mean mean;
    Step step;
    Share share;
    Word* output;
    std::array<unsigned,20> labels{};
    Word visited=0;

    Row shrink(const Row& w) const {
        Word sum=0,used=0;
        Row q{},r{};
        for (Word v:w) sum+=v;
        assert(sum<CAP);
        for (int i=0;i<16;++i) {
            Word packed=share(sum,w[i]);
            q[i]=packed/CAP;
            r[i]=packed%CAP;
            assert(q[i]==W/32+(W/2)*w[i]/sum && r[i]==(W/2)*w[i]%sum);
            used+=q[i];
        }
        assert(used<=W && W-used<16);
        // Count strictly larger residues and earlier ties, without sorting.
        for (int i=0;i<16;++i) {
            Word rank=0;
            for (int j=0;j<16;++j) rank+=r[j]>r[i] || (r[j]==r[i] && j<i);
            q[i]+=rank<W-used;
        }
        return q;
    }

    Row inputs(int t) const {
        Row x{};
        x.fill(U/2);
        x[0]=0;
        x[1]=U;
        if (t) x[3]=U*labels[t-1];
        int index=6;
        for (int k:{0,1,2,3,4,8,16,24}) {
            Word n=0,ones=0;
            for (int i=k;i<t;++i) {
                bool same=true;
                for (int m=1;m<=k;++m) if (labels[i-m]!=labels[t-m]) {same=false;break;}
                if (same) {++n;ones+=labels[i];}
            }
            x[index++]=((2*ones+1)*U+n+1)/(2*(n+1));
        }
        return x;
    }

    Word forecast(const Row& weights,const Row& x) const {
        Word s=0,a=0;
        for (int i=0;i<16;++i) {s+=weights[i];a+=weights[i]*x[i];}
        assert(s>0 && s<CAP);
        Word pred=mean(s,a);
        assert(pred==(2*a+s)/(2*s));
        return pred;
    }

    Row advance(const Row& w,Word q,const Row& x,unsigned y) const {
        Row updated{};
        for (int i=0;i<16;++i) {
            Word v=step(w[i],q,x[i],y);
            assert(v>0 && v<CAP);
            updated[i]=v;
        }
        return updated;
    }

    void walk(int t,Word prefix,Row a,Row b,const Row& c,const Scores& loss) {
        ++visited;
        if (t==20) {
            std::copy(loss.begin(),loss.end(),output+6*prefix);
            return;
        }
        if (t && t%5==0) {a=shrink(a);b=reset();}
        Row x=inputs(t);
        Word s=forecast(a,x),r=forecast(b,x),h=forecast(c,x);
        Scores forecasts{2*s,2*r,2*h,r+h,2*x[6],U};
        for (unsigned y:{0u,1u}) {
            labels[t]=y;
            Scores next{};
            for (int i=0;i<6;++i) {
                Word d=y ? 2*U-forecasts[i] : forecasts[i];
                next[i]=loss[i]+d*d;
            }
            walk(t+1,2*prefix+y,advance(a,s,x,y),advance(b,r,x,y),advance(c,h,x,y),next);
        }
    }
};
}

extern "C" std::uint64_t enumerate20(Mean mean,Step step,Share share,Word* output) {
    Check check{mean,step,share,output};
    check.walk(0,0,reset(),reset(),reset(),Scores{});
    return check.visited;
}
