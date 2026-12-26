#include "quadratic_counts.cc"

namespace {
// For bit i, visit exactly the subsets containing i. Their right-hand sides
// have no i and stay fixed during this pass. No training rows are needed.
bool undo(uint32_t* h, int i, bool flip) {
    const uint64_t bit = uint64_t{1}<<i;
    const uint64_t next = flip ? 0 : bit<<1;
    auto update = [=](uint64_t subset, int degree) -> bool {
        const auto dst = table.index(subset|bit);
        const auto src = table.index(subset|next);
        for (int offset=0; offset<=(degree<=2 ? S : 0); offset+=S) {
            auto a=h[offset+dst],b=h[offset+src];
            if (a>h[offset] || b>h[offset]) return false;
            if (flip) {
                if (a>b) return false;
                h[offset+dst]=b-a;
            } else {
                if (((subset&next) && a!=0) || a>h[offset]-b) return false;
                h[offset+dst]=a+b;
            }
        }
        return true;
    };
    if (!update(0,1)) return false;
    for (int j=0;j<B;++j) if (j!=i) {
        uint64_t u=uint64_t{1}<<j;
        if (!update(u,2)) return false;
        for (int k=j+1;k<B;++k) if (k!=i) {
            uint64_t v=u|(uint64_t{1}<<k);
            if (!update(v,3)) return false;
            for (int l=k+1;l<B;++l) if (l!=i)
                if (!update(v|(uint64_t{1}<<l),4)) return false;
        }
    }
    return true;
}
}

extern "C" int restore64(uint32_t* h, int capacity,uint64_t mask,int intervals) {
    if (capacity!=S+D || !h[0] || h[0]>200000 || h[S]>h[0] || (mask&65535)
        || intervals<0 || intervals>1) return 1;
    for (int j=1;j<S+D;++j) if (h[j]>h[j<S?0:S]) return 1;
    for (int i=16;i<64;++i) if ((mask>>i)&1)
        if (!undo(h,i,true)) return 1;
    if (intervals) {
        for (auto bounds : {std::array<int,2>{0,6},{6,9},{9,13},{13,16}}) {
            for (int i=bounds[1]-2;i>=bounds[0];--i)
                if (!undo(h,i,false)) return 1;
        }
    }
    for (int j=0;j<D;++j) if (h[S+j]>h[j]) return 1;
    return 0;
}
