// Quantized consumer for the archived 384-dimensional feature model.
// Fixed Q24 embeddings and field, exact Q48 dots, binary factor table for exp.
#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <numeric>
#include <vector>
using i32 = std::int32_t;
using i64 = std::int64_t;
using u64 = std::uint64_t;
using u128 = unsigned __int128;
constexpr i64 Q = i64(1)<<24;
constexpr u64 H = u64(1)<<56;
constexpr int D=384;

extern "C" void dots(int n, int m, const i32* a, const i32* b, i64* out) {
    for(int i=0;i<n;++i) for(int j=0;j<m;++j) {
        i64 s=0;
        const i32* l=a+i*D;
        const i32* r=b+j*D;
        for (int k=0;k<D;++k) s+=i64(l[k])*r[k];
        out[i*m+j]=s;
    }
}

template<int N> bool soft(const std::array<i64,N>& x, const u64* table, i32* out) {
    auto top=*std::max_element(x.begin(),x.end());
    std::array<u64,N> e;
    u64 sum=0;
    for(int i=0;i<N;++i) {
        u64 mask=static_cast<u64>(top-x[i]), w=H;
        if(mask >= (u64(1)<<50)) return false;
        for(int j=0;mask;j++,mask>>=1) {
            if(mask&1) w=(u128(w)*table[j]+H/2)>>56;
        }
        e[i]=w;
        sum+=w;
    }
    if(sum < H) return false;
    for(int i=0;i<N;++i) out[i]=(u128(e[i])*Q+sum/2)/sum;
    return true;
}

extern "C" int readout(
    int n, int m, int p, const i64* xx, const i64* xc, const i32* labels,
    const i32* field, const u64* table, i32* selected, i32* seed, i32* mix,
    i64* scores, i32* predictions) {
    if(n<1 || m<13 || p<10) return 1;
    for(int j=0;j<p;++j) if(labels[j]<0 || labels[j]>=10) return 2;
    for(int j=0;j<m*10;++j) if(field[j]<0 || field[j]>Q) return 3;
    for(int j=0;j<50;++j) if(table[j]>H) return 4;
    std::vector<i32> order(m);
    for (int i=0;i<n;++i) {
        const i64* sx=xx+i*m;
        const i64* sc=xc+i*p;
        std::iota(order.begin(),order.end(),0);
        auto cmp=[sx](int l,int r) {return sx[l]!=sx[r]?sx[l]>sx[r]:l<r;};
        std::partial_sort(order.begin(),order.begin()+13,order.end(),cmp);
        std::copy_n(order.begin(),13,selected+13*i);
        std::array<i64,12> near{};
        for(int k=0;k<12;++k) near[k]=sx[order[k]];
        std::array<i64,10> prior;
        prior.fill(std::numeric_limits<i64>::min());
        for(int j=0;j<p;++j) prior[labels[j]]=std::max(prior[labels[j]],sc[j]);
        for(i64 v:prior) if(v==std::numeric_limits<i64>::min()) return 5;
        i32* b=seed+10*i;
        i32* r=mix+12*i;
        if(!soft<10>(prior,table,b) || !soft<12>(near,table,r)) return 6;
        i64* y=scores+10*i;
        for(int j=0;j<10;++j) {
            y[j]=Q*b[j];
            for(int k=0;k<12;++k) y[j]+=3*i64(r[k])*field[10*order[k]+j];
        }
        predictions[i]=std::max_element(y,y+10)-y;
    }
    return 0;
}
