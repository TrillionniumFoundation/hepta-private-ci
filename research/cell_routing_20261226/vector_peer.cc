#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <vector>
#include <array>
#include <algorithm>

namespace {
constexpr uint32_t N=64, P=2081, MAGIC=0x31564348;
using Frame=std::array<uint32_t,4>;
static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);

bool send(const Frame& frame,const void* p) {
    return std::fwrite(frame.data(),4,4,stdout)==4 &&
           std::fwrite(p,1,frame[3],stdout)==frame[3] && std::fflush(stdout)==0;
}

uint16_t pair_id(int i,int j) {
    return static_cast<uint16_t>(65+i*(127-i)/2+j-i-1);
}
}

int main(int argc,char** argv) {
    uint32_t one=1;
    if (argc!=3 || *reinterpret_cast<uint8_t*>(&one)!=1) return 1;
    char* end=nullptr;
    unsigned long id=std::strtoul(argv[1],&end,10);
    if (id>=26 || !argv[1][0] || *end) return 1;
    uint32_t peer=static_cast<uint32_t>(id);
    FILE* f=std::fopen(argv[2],"rb");
    if (!f) return 2;
    std::vector<uint16_t> keys;
    std::vector<size_t> ptr{0};
    std::array<uint16_t,2*P> stats{};
    for (;;) {
        uint8_t row[66];
        auto got=std::fread(row,1,66,f);
        if (!got && std::feof(f)) break;
        if (got!=66 || row[64]!=1 || row[65]>1 || ptr.size()>65535) return 3;
        int active[64],m=0;
        for (unsigned i=0;i<N;++i) {
            if (row[i]>1) return 3;
            if (row[i]) active[m++]=i;
        }
        for (int i=0;i<m;++i) keys.push_back(active[i]);
        keys.push_back(64);
        for (int i=0;i<m;++i)
            for (int j=i+1;j<m;++j)
                keys.push_back(pair_id(active[i],active[j]));
        for (size_t i=ptr.back();i<keys.size();++i) {
            ++stats[keys[i]];
            stats[P+keys[i]]+=row[65];
        }
        ptr.push_back(keys.size());
    }
    if (std::fclose(f) || ptr.size()<2) return 3;
    std::vector<unsigned> active;
    for (unsigned i=0;i<P;++i) if (stats[i]) active.push_back(i);
    const uint32_t width=8*active.size();
    if (!send({MAGIC,peer,0,4*P},stats.data())) return 4;
    double v[P]{},r[P],packed[P];
    for (uint32_t step=1;step!=0;++step) {
        Frame h;
        size_t got=std::fread(h.data(),1,16,stdin);
        if (!got && std::feof(stdin)) return 0;
        if (got!=16 || h!=Frame{MAGIC,peer,step,width}) return 5;
        if (std::fread(packed,1,width,stdin)!=width) return 5;
        for (size_t i=0;i<active.size();++i) {
            if (!std::isfinite(packed[i])) return 6;
            v[active[i]]=packed[i];
        }
        std::fill(r,r+P,0.);
        for (size_t i=1;i<ptr.size();++i) {
            double a=0.;
            for (size_t j=ptr[i-1];j<ptr[i];++j) a+=v[keys[j]];
            for (size_t j=ptr[i-1];j<ptr[i];++j) r[keys[j]]+=a;
        }
        for (size_t i=0;i<active.size();++i) {
            packed[i]=r[active[i]];
            if (!std::isfinite(packed[i])) return 6;
        }
        if (!send(h,packed)) return 4;
    }
    return 7;
}
