// An independent one-sided recurrence. The same upper table is computed at two precisions.
#include <algorithm>
#include <cstdint>
#include <vector>

using U = std::uint64_t;
using Wide = unsigned __int128;

template<typename T> static inline T worst(const T& A, const T& B, const T& C,
                                          const T& D, const T& E) {
    const T a=94*A, b=95*B-E, c=96*C-2*E, d=98*D-4*E;
    const T u=std::max(std::max(2*a,a+b),2*c);
    return 96*E+b+u+std::max(a+u,3*d);
}

template<typename T, int precision>
static int solve(int n, int split, int width, const std::int32_t* w,
                 const std::int32_t* cutoff, U* first, U* second) {
    constexpr int top=7168;
    constexpr T unit=T(1)<<precision;
    if (n<1 || n>511 || split<1 || split>n || w[0]<=0 || w[0]>=1024 ||
        w[4]>=0 || w[4]<=-4096 || width!=top+n*w[0]+2) return 1;
    for (int i=1;i<=4;i++) if (w[i]>=w[i-1]) return 2;
    const int pad=w[0],len=width+pad-w[4];
    std::vector<T> x(len),y(len);
    auto copy=[width,pad](const auto& src,U* dst) {
        for (int j=0;j<width;j++) {
            const Wide value=src[j+pad];
            dst[2*j]=U(value);
            dst[2*j+1]=U(value>>64);
        }
    };
    for (int r=1;r<=n;r++) {
        if (cutoff[r]<0 || cutoff[r]>top) return 3;
        std::fill(x.begin(),x.begin()+pad+cutoff[r]+1,unit);
        const T* a=x.data()+pad-w[0];
        const T* b=x.data()+pad-w[1];
        const T* c=x.data()+pad-w[2];
        const T* d=x.data()+pad-w[3];
        const T* e=x.data()+pad-w[4];
        T before=unit;
        for (int i=0;i<=top+r*w[0];i++) {
            const T amount=(worst(a[i],b[i],c[i],d[i],e[i])+659)/660;
            if (amount>before) return 4;
            y[pad+i]=before=amount;
        }
        std::swap(x,y);
        if (r==split) copy(x,first);
        if (r==n) copy(x,second);
    }
    return 0;
}

extern "C" int integrate(int precision, int n, int split, int width,
                         const std::int32_t* w, const std::int32_t* cutoff,
                         U* first, U* second) {
    if (precision==54) return solve<U,54>(n,split,width,w,cutoff,first,second);
    if (precision==118) return solve<Wide,118>(n,split,width,w,cutoff,first,second);
    return 5;
}
