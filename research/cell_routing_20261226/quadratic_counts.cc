#include <cstdint>
#include <array>

namespace {
constexpr int B=64, D=2081, S=679121;
constexpr int start[]={0,1,65,2081,43745,S};

struct Table {
    uint32_t c[B+1][5]{};
    std::array<uint64_t,D> monomials{};
    Table() {
        c[0][0]=1;
        for (int i=1; i<=B; ++i) {
            c[i][0]=1;
            for (int j=1; j<=4; ++j) c[i][j]=c[i-1][j]+c[i-1][j-1];
        }
        for (int i=0; i<B; ++i) monomials[i]=uint64_t{1}<<i;
        int at=B+1;
        for (int i=0; i<B; ++i)
            for (int j=i+1; j<B; ++j)
                monomials[at++]=monomials[i]|monomials[j];
    }
    int index(uint64_t bits) const {
        int r=0,k=0;
        for (; bits; bits&=bits-1) r+=c[__builtin_ctzll(bits)][++k];
        return start[k]+r;
    }
};

const Table table;
}

// h has S feature entries followed by D target entries.
// Caller provides separate storage of the stated capacities.
extern "C" int accumulate64(const uint8_t* x,const uint8_t* y,int n,
                             uint32_t* h,int capacity) {
    if (n<1 || n>200000 || capacity!=S+D) return 1;
    for (int r=0;r<n;++r) {
        if (y[r]>1 || x[r*65+64]!=1) return 1;
        for (int i=0;i<B;++i) if (x[r*65+i]>1) return 1;
    }
    for (int i=0;i<S+D;++i) h[i]=0;
    uint32_t* label=h+S;
    for (int r=0;r<n;++r) {
        int active[B],m=0;
        for (int i=0;i<B;++i) if (x[65*r+i]) active[m++]=i;
        ++h[0];
        label[0]+=y[r];
        for (int a=0;a<m;++a) {
            int ia=active[a];
            ++h[start[1]+ia];
            label[start[1]+ia]+=y[r];
            for (int b=a+1;b<m;++b) {
                int ib=ia+table.c[active[b]][2];
                ++h[start[2]+ib];
                label[start[2]+ib]+=y[r];
                for (int c=b+1;c<m;++c) {
                    int ic=ib+table.c[active[c]][3];
                    ++h[start[3]+ic];
                    for (int e=c+1;e<m;++e) {
                        int ie=ic+table.c[active[e]][4];
                        ++h[start[4]+ie];
                    }
                }
            }
        }
    }
    return 0;
}

extern "C" int expand64(const uint32_t* h,int capacity,double* gram,int rows,double* rhs) {
    if (capacity!=S+D || rows!=D || h[0]==0 || h[0]>200000) return 1;
    for (int i=1;i<S+D;++i) if (h[i]>h[0]) return 1;
    for (int i=0;i<D;++i) {
        auto a=table.monomials[i];
        rhs[i]=h[S+table.index(a)];
        for (int j=0;j<=i;++j) {
            const int pos=table.index(a|table.monomials[j]);
            gram[i*D+j]=gram[j*D+i]=h[pos];
        }
    }
    return 0;
}
