// Direct exhaustive scan, accumulating the past prefixes separately.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <vector>

using I = std::int32_t;
using L = std::int64_t;
using Row = std::array<I,20>;

struct Winners {
    L count=0;
    std::array<L,5> best{};
    void accept(L worst,L total,L hits,I i,I j) {
        ++count;
        best = std::max(best, std::array<L,5>{worst,total,hits,-i,-j});
    }
    void print() const {
        std::printf("%lld %lld %lld %lld %lld %lld\n",(long long)count,(long long)best[0],
                    (long long)best[1],(long long)best[2],-(long long)best[3],-(long long)best[4]);
    }
};

int main() {
    I n;
    if (std::fread(&n,4,1,stdin)!=1 || n<=0 || n>117649) return 1;
    std::vector<Row> x(n);
    for (int k=0;k<20;++k) for (int i=0;i<n;++i) {
        I t;
        if (std::fread(&t,4,1,stdin)!=1 || t<=-(1<<29) || t>=(1<<29)) return 2;
        x[i][4*((k/2)%5)+2*(k/10)+(k%2)] = t;
    }
    if (std::fgetc(stdin)!=EOF) return 3;
    Winners mix[5],single[5];
    std::vector<std::pair<I,I>> all;
    for (int i=0;i<n;++i) {
        const Row& a=x[i];
        for (int j=i;j<n;++j) {
            const Row& b=x[j];
            I worst=std::numeric_limits<I>::max();
            L total=0,hit=0;
            for (int t=0;t<5;++t) {
                const int p=4*t;
                const I west=a[p]+b[p], east=a[p+2]+b[p+2];
                const I h=a[p+1]+b[p+1], g=a[p+3]+b[p+3];
                if ((west<=0)|(east<=0)|(h<0)|(g<0)) break;
                worst=std::min(worst,std::min(west,east));
                total+=L(west)+east;
                hit+=L(h)+g;
                mix[t].accept(worst,total,hit,i,j);
                if (i==j) single[t].accept(worst,total,hit,i,j);
                if (t==4 && all.size()<100000) all.emplace_back(i,j);
            }
        }
    }
    for (int t=0;t<5;++t) {
        mix[t].print();
        single[t].print();
    }
    for (auto [i,j]:all) std::printf("%d %d\n",i,j);
    return 0;
}
