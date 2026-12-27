// Self-contained synthetic IEEE binary32 witness, no model inputs or runtime.
#include <algorithm>
#include <array>
#include <bit>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
using I = std::int64_t;
constexpr I n = I(1) << 23, t = 2*n;
static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float)==4);
static_assert(std::numeric_limits<double>::digits>=53);
static void check(bool x) {
    if (!x) throw std::runtime_error("native check failed");
}
static float add(float x, float y) { volatile float z = x+y; return z; }
static float mul(float x, float y) { volatile float z = x*y; return z; }
static I err(I m, I q, I target) { return std::abs(m*q-n*target); }
static I nearest(I m, I target) {
    I j = (n*target)/m;
    I step = j >= t ? 2 : 1;
    j -= j % step;
    const auto a = err(m,j,target), b = err(m,j+step,target);
    if (a>b || (a==b && (j/step)%2)) j+=step;
    check(j>=n && j<=2*t && (j<t || j%2==0));
    return j;
}
int main() {
    check(std::fegetround()==FE_TONEAREST);
    // Nonzero coordinates of a 768-dimensional rank-one problem.
    // s=1/2, B=1, A=(2, 2+2^-16), w=(0,-2^-23).
    constexpr I v=t+129;
    I best=n*t, bestm=0, u=0, w=0, count=0;
    for (I m=n; m<t; ++m) {
        I p=nearest(m,t), q=nearest(m,v);
        I e=std::max(err(m,p,t),err(m,q,v));
        if (e<best) {
            best=e; bestm=m; u=p; w=q; count=0;
        }
        if (e==best) ++count;
    }
    const float b=float(bestm)/n, a0=float(u)/t, a1=float(w)/t;
    const double d=std::max(std::abs(double(b)*a0-1),
                            std::abs(double(b)*a1-double(v)/t));
    check(d*n*t==best && 0<best && best<n);
    // Two staged factorizations with identical exact products. No overflow.
    auto run=[](float a, float b) {
        std::array<float,768> h{1.f,0x1p-24f}, A{a,a};
        float inner=0;
        for(int i=0;i<768;++i) inner=add(inner,mul(h[i],A[i]));
        return add(647.f/32768,mul(inner,b));
    };
    auto first=std::bit_cast<std::uint32_t>(run(1,3));
    auto second=std::bit_cast<std::uint32_t>(run(3,1));
    check(second==first+1);
    // Same bias, fixed all-valid slots. Auxiliary scalar heads only.
    auto top=[](float x) { return 1.f/(1.f+std::exp(-x)); };
    const float p=top(1), q=top(.5f), m=add(p,-.68f);
    check(p>q && q>.5f && m>0 && add(q,-.68f)<0);
    std::cout<<"{\"mantissas\":"<<n<<",\"best_count\":"<<count
             <<",\"minimax_num\":"<<best<<",\"denom\":"<<n*t
             <<",\"fixed_one_num\":"<<n<<",\"B_num\":"<<bestm
             <<",\"A_num\":["<<u<<","<<w<<"],\"staged_words\":["
             <<first<<","<<second<<"],\"same_top_choice\":true,"
             <<"\"flip_threshold_head\":true,\"flip_constant_head\":false}\n";
}
