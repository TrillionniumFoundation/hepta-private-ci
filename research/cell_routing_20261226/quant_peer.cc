#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>

namespace {
constexpr unsigned P=2081,M=0x31564348;
using Header=std::array<uint32_t,4>;
using Vec=std::array<double,P>;
static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
struct Local {
    std::array<uint16_t,2*P> stats{};
    std::vector<uint16_t> terms,active;
    std::vector<unsigned> cut{0};
    bool load(FILE* f) {
        for (;;) {
            uint8_t x[66];
            size_t bytes=std::fread(x,1,66,f);
            if (!bytes && std::feof(f)) break;
            if (bytes!=66 || cut.size()>65535 || x[64]!=1 ||
                *std::max_element(x,x+66)>1) return false;
            unsigned before=cut.back();
            for (unsigned i=0;i<64;++i) if (x[i]) terms.push_back(i);
            unsigned end=terms.size();
            terms.push_back(64);
            for (unsigned a=before;a<end;++a) {
                unsigned i=terms[a],base=64+i*(127-i)/2-i;
                for (unsigned b=a+1;b<end;++b) terms.push_back(base+terms[b]);
            }
            cut.push_back(terms.size());
            for (unsigned a=before;a<cut.back();++a) {
                ++stats[terms[a]];
                stats[P+terms[a]]+=x[65];
            }
        }
        for (unsigned j=0;j<P;++j) if (stats[j]) active.push_back(j);
        return cut.size()>1;
    }
    Vec multiply(const Vec& v) const {
        Vec r{};
        for (unsigned a=1;a<cut.size();++a) {
            double u=0;
            for (unsigned j=cut[a-1];j<cut[a];++j) u+=v[terms[j]];
            for (unsigned j=cut[a-1];j<cut[a];++j) r[terms[j]]+=u;
        }
        return r;
    }
    bool transfer(const Header& h) const {
        const unsigned mode=h[0]-M,bits=mode&255;
        bool center=mode&256;
        if (mode>=512 || (bits!=8 && bits!=16 && bits!=64) || (bits==64 && center)) return false;
        if (h[3]!=(bits==64 ? 0:8)+bits/8*active.size()) return false;
        uint8_t buf[8*P];
        if (std::fread(buf,1,h[3],stdin)!=h[3]) return false;
        double step=1;
        if (bits!=64) std::memcpy(&step,buf,8);
        if (!std::isfinite(step) || !(step>0)) return false;
        Vec v{};
        double sum=0;
        for (unsigned j=0;j<active.size();++j) {
            unsigned k=active[j];
            if (bits==64) std::memcpy(&v[k],buf+8*j,8);
            if (bits==16) {
                int16_t code;
                std::memcpy(&code,buf+8+2*j,2);
                if (code==-32768) return false;
                v[k]=code*step;
            }
            if (bits==8) {
                int8_t code;
                std::memcpy(&code,buf+8+j,1);
                if (code==-128) return false;
                v[k]=code*step;
            }
            if (!std::isfinite(v[k])) return false;
            sum+=stats[k]*v[k];
        }
        Vec r=multiply(v);
        double maximum=0;
        for (unsigned k:active) {
            if (center) r[k]=(r[k]-stats[k]*(sum/stats[64]))/std::sqrt(stats[k]);
            if (!std::isfinite(r[k])) return false;
            maximum=std::max(maximum,std::abs(r[k]));
        }
        if (bits!=64) {
            step=maximum==0?1:maximum/(bits==16?32767:127);
            if (!std::isfinite(step) || !(step>0)) return false;
            std::memcpy(buf,&step,8);
        }
        for (unsigned j=0;j<active.size();++j) {
            double a=r[active[j]];
            if (bits==64) std::memcpy(buf+8*j,&a,8);
            else {
                double code=std::nearbyint(a/step);
                if (std::abs(code)>(bits==16?32767:127)) return false;
                if (bits==16) {
                    int16_t q=static_cast<int16_t>(code);
                    std::memcpy(buf+8+2*j,&q,2);
                } else {
                    int8_t q=static_cast<int8_t>(code);
                    std::memcpy(buf+8+j,&q,1);
                }
            }
        }
        return std::fwrite(h.data(),4,4,stdout)==4 && std::fwrite(buf,1,h[3],stdout)==h[3]
            && !std::fflush(stdout);
    }
};
}

int main(int argc,char** argv) {
    uint32_t x=1;
    if (argc!=3 || *reinterpret_cast<uint8_t*>(&x)!=1) return 1;
    uint32_t id=0;
    if (!argv[1][0]) return 1;
    for (const char* p=argv[1];*p;++p) {
        if (*p<'0'|| *p>'9') return 1;
        id=id*10+(*p-'0');
        if (id>=26) return 1;
    }
    FILE* f=std::fopen(argv[2],"rb");
    Local data;
    if (!f || !data.load(f) || std::fclose(f)) return 2;
    Header head{M,id,0,4*P};
    if (std::fwrite(head.data(),4,4,stdout)!=4 || std::fwrite(data.stats.data(),2,2*P,stdout)!=2*P
        || std::fflush(stdout)) return 3;
    for (uint32_t n=1;n;++n) {
        auto len=std::fread(head.data(),1,16,stdin);
        if (!len && std::feof(stdin)) return 0;
        if (len!=16 || head[1]!=id || head[2]!=n || !data.transfer(head)) return 4;
    }
    return 5;
}
