// Count all ordered deterministic pairs remaining after aggregate pruning.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <vector>
using I = std::int32_t;
using L = std::int64_t;
using Row = std::array<I,35>;
using Entry = std::array<L,6>;
constexpr int N = 117649;

bool read(I* a,int n) {
    if (std::fread(a,sizeof(I),n,stdin)!=std::size_t(n)) return false;
    for (int i=0;i<n;i++) if (L(a[i])<=-(1LL<<29)||L(a[i])>=(1LL<<29)) return false;
    return true;
}

int main() {
    I dims[2], floor[22], test[4][13];
    if (!read(dims,2)||!read(floor,22)) return 1;
    for (auto& x:test) if (!read(x,13)) return 2;
    for (auto d:dims) if (d<0||d>N) return 3;
    std::vector<Row> left(dims[0]),right(dims[1]);
    for (auto* p:{&left,&right}) for (auto& x:*p) if (!read(x.data(),35)) return 4;
    if (std::fgetc(stdin)!=EOF) return 5;
    L hist[14]{};
    Entry best={-1,0,0,0,0,0};
    L passing=0;
    for (I i=0;i<dims[0];++i) {
        auto& a=left[i];
        for (I j=0;j<dims[1];++j) {
            auto& b=right[j];
            if (a[21]+b[21]<floor[21] || a[20]+b[20]<floor[20]) continue;
            I k=0;
            for (;k<20;++k) if (a[k]+b[k]<floor[k]) break;
            if (k!=20) continue;
            I wins=13;
            for (auto& c:test) {
                I cnt=0;
                for (int s=0;s<13;++s) cnt+=(a[s+22]+b[s+22]>c[s]);
                wins=std::min(wins,cnt);
            }
            ++hist[wins];
            passing+=wins>=9;
            L low=(1LL<<32), hits=low, total=0;
            for (k=0;k<22;k+=2) {
                L g=L(a[k])+b[k]-floor[k]+1;
                low=std::min(low,g);
                hits=std::min(hits,L(a[k+1])+b[k+1]-floor[k+1]);
                total+=g;
            }
            best=std::max(best,Entry{wins,low,hits,total,-L(i),-L(j)});
        }
    }
    if (std::fwrite(hist,8,14,stdout)!=14||std::fwrite(best.data(),8,6,stdout)!=6||
        std::fwrite(&passing,8,1,stdout)!=1) return 6;
    return 0;
}
