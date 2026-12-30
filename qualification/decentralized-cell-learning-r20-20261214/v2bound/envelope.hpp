// Integer path counting for the frozen clustered V2 statistical recurrence.
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <algorithm>
#include <vector>
#include <gmpxx.h>

using U = unsigned __int128;
constexpr int Q = 80;
constexpr U ONE = U(1) << Q, TARGET = 320*ONE;
constexpr int LAST = 4096;
constexpr int FIRST = 20;
using Counts = std::array<mpz_class,3>;
struct State {
    Counts live;  // guaranteed-crossing, possible-crossing and fixed-only rules
    U minA=0, maxA=0;
};

static U integer(const mpz_class& x) {
    std::array<uint64_t,2> a{};
    size_t count;
    assert(x>=0 && mpz_sizeinbase(x.get_mpz_t(),2)<=100);
    mpz_export(a.data(),&count,-1,sizeof(uint64_t),0,0,x.get_mpz_t());
    return U(a[0])+(U(a[1])<<64);
}

static std::array<U,7> high_point(int n,int k) {
    std::array<U,7> a;
    for(int j=1;j<=7;++j) {
        mpz_class u,v;
        int d=1<<j;
        mpz_ui_pow_ui(u.get_mpz_t(),d+1,k);
        mpz_ui_pow_ui(v.get_mpz_t(),d-1,n-k);
        u*=v;
        if(j*n<Q) u<<=Q-j*n;
        else u>>=j*n-Q;
        a[j-1]=integer(u);
    }
    return a;
}

static U update(U capital,int t,int k,bool plus,bool up) {
    int b=32-__builtin_clz(t+1);
    unsigned den=1U<<b;
    unsigned num=2*k>t ? ((2*k-t)*den)/(2*t) : 0;
    assert(num<=den/2 && capital<4096*ONE);
    U prod=capital*(plus ? den+num : den-num);
    return (prod+(up ? den-1 : 0))>>b;
}

static void report(const std::vector<State>& state,int n,int high) {
    for(int mode=0;mode<3;++mode) {
        std::cout<<n<<" "<<mode;
        for(int k=0;k<=high;++k) std::cout<<" "<<state[k].live[mode].get_str(16);
        std::cout<<"\n";
    }
}

int envelope() {
    std::vector<State> prev(LAST+1),next(LAST+1);
    prev[0].minA=prev[0].maxA=ONE;
    prev[0].live={1,1,1};
    int top=0;
    for(int n=1;n<=LAST;++n) {
        auto fixed=high_point(n,top+1);
        int newtop=0;
        for(int k=top+1;k>=0;--k) {
            U F=0;
            for(int j=1;j<=7;++j) {
                int d=1<<j;
                F+=fixed[j-1];
                fixed[j-1]=fixed[j-1]*(d-1)/(d+1);
            }
            assert(n<FIRST || F>=TARGET || F+256<TARGET);
            State& s=next[k];
            s.minA=4096*ONE;
            s.maxA=0;
            for(auto& z:s.live) z=0;
            for(int plus=0;plus<=1;++plus) {
                int i=k-plus;
                if(i<0 || i>top) continue;
                const auto& p=prev[i];
                if(p.live[0]>0) {
                    U value=update(p.minA,n-1,i,plus,false);
                    if(n<FIRST || F+value<TARGET) {
                        s.minA=std::min(s.minA,value);
                        s.live[0]+=p.live[0];
                    }
                }
                if(p.live[1]>0) {
                    U value=update(p.maxA,n-1,i,plus,true);
                    if(n<FIRST || F+256+value<TARGET) {
                        s.maxA=std::max(s.maxA,value);
                        s.live[1]+=p.live[1];
                    }
                }
                if(n<FIRST || F<TARGET) s.live[2]+=p.live[2];
            }
            assert(s.live[1]<=s.live[0] && s.live[0]<=s.live[2]);
            if(s.live[2]>0) newtop=std::max(newtop,k);
        }
        top=newtop;
        prev.swap(next);
        if(n==20 || n==24 || n==40 || n==256 || n==1024 || n==4096)
            report(prev,n,top);
    }
    return 0;
}
