// Finite-window stopping shape under one working law. Its calibration uses
// separate integer bounds against all adaptive choices of eight null laws.
#include <algorithm>
#include <cstdint>
#include <vector>

using U = std::uint64_t;
constexpr int grid = 1024;
constexpr int top = 7*grid;
constexpr int den = 660;
constexpr int mass = 132*256*96;
constexpr int horizon = 511;
constexpr U value = U(1)<<32;
constexpr U risk = U(1)<<54;
constexpr int pad = 4*grid+1;

static int validate(int n, const int32_t* score) {
    if (n<1 || n>horizon || score[0]<=0 || score[0]>=grid) return 1;
    for (int j=1;j<4;j++) if (score[j]<=0 || score[j]>score[0]) return 2;
    if (score[4]>=0 || score[4]<=-4*grid) return 3;
    return 0;
}

extern "C" int shape(int n, const int32_t* score, const U* alt,
                     const U* cost, int32_t* cutoff) {
    if (validate(n,score)) return 1;
    U total=0;
    for (int j=0;j<5;j++) {
        if (alt[j]>mass) return 2;
        total+=alt[j];
    }
    if (total!=mass || cost[grid]!=value || cost[grid+top]<=value*n) return 3;
    for (int j=1;j<=grid+top;j++) if (cost[j]<cost[j-1]) return 4;
    const int width=top+n*score[0]+grid+pad+1;
    std::vector<U> prev(width), now(width);
    cutoff[0]=0;
    for (int r=1;r<=n;r++) {
        // d = log(price) - score_so_far. Negative d always exercises.
        int stop=-1;
        bool continued=false;
        for (int d=-score[0];d<=top+(r-1)*score[0];d++) {
            U wait=0;
            if (d>=0) {
                for (int j=0;j<5;j++) wait+=alt[j]*prev[grid+d-score[j]];
                wait/=mass;
            }
            const bool take=d<=top && U(r)*value>=wait+cost[grid+d];
            if (take) {
                if (continued) return 5;
                stop=d;
                now[grid+d]=U(r)*value-cost[grid+d];
            } else {
                continued=true;
                now[grid+d]=wait;
            }
        }
        if (stop<0 || stop>=top) return 6;
        cutoff[r]=stop;
        std::swap(now,prev);
    }
    return 0;
}

struct Bounds { U low, high; };

extern "C" int calibrate(int n, int split, const int32_t* score, const int32_t* cutoff,
                         const U* laws, U* left, U* right) {
    if (validate(n,score) || split<1 || split>n) return 1;
    for (int j=0;j<8;j++) {
        U total=0;
        for (int i=0;i<5;i++) {
            const U item=laws[5*j+i];
            if (item>den) return 2;
            total+=item;
        }
        if (total!=den) return 3;
    }
    const int width=top+n*score[0]+2;
    std::vector<Bounds> prev(width+grid+pad), now(width+grid+pad);
    for (int r=1;r<=n;r++) {
        if (cutoff[r]<0 || cutoff[r]>top) return 4;
        std::fill(prev.begin(),prev.begin()+grid+cutoff[r]+1,Bounds{risk,risk});
        for (int d=0;d<=top+r*score[0];d++) {
            // Constant dimensions let the compiler keep the five successors in registers.
            Bounds succ[5];
            for (int i=0;i<5;i++) succ[i]=prev[grid+d-score[i]];
            U low=0,high=0;
            for (int j=0;j<8;j++) {
                U a=0,b=0;
                for (int i=0;i<5;i++) {
                    a+=laws[5*j+i]*succ[i].low;
                    b+=laws[5*j+i]*succ[i].high;
                }
                low=std::max(low,a);
                high=std::max(high,b);
            }
            now[grid+d]={low/den,(high+den-1)/den};
        }
        std::swap(now,prev);
        if (r==split || r==n)
            for (int d=0;d<width;d++) {
                const Bounds a=prev[grid+d];
                if (a.low>a.high || a.high>risk || a.high-a.low>U(r)) return 5;
                if (r==split) {left[2*d]=a.low; left[2*d+1]=a.high;}
                if (r==n) {right[2*d]=a.low; right[2*d+1]=a.high;}
            }
    }
    return 0;
}
