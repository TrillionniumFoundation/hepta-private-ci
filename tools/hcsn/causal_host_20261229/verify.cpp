// Independent offline F32 packet and CellHead arithmetic check, not a Rust runtime.
#include <array>
#include <algorithm>
#include <bit>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#include <openssl/sha.h>

using B = std::vector<unsigned char>;
using I = std::int64_t;
using V = std::vector<I>;
using D = std::array<unsigned char,32>;
constexpr I Q = 1LL << 24;

void require(bool ok, const char *what) {
    if (!ok) throw std::runtime_error(what);
}
D digest(const B &bytes) {
    D d{};
    require(SHA256(bytes.data(),bytes.size(),d.data())!=nullptr,"digest");
    return d;
}
std::string hex(const D &d) {
    std::string s;
    for(auto c:d) {
        s+="0123456789abcdef"[c>>4];
        s+="0123456789abcdef"[c&15];
    }
    return s;
}
struct Pack {
    B data;
    explicit Pack(const std::string &raw):data(raw.begin(),raw.end()){}
    Pack &u(std::uint64_t v) {
        for (int i=7;i>=0;--i) data.push_back((v>>(i*8))&255);
        return *this;
    }
    Pack &id(const std::string &s) {
        u(s.size()); data.insert(data.end(),s.begin(),s.end()); return *this;
    }
    Pack &q(const V &values) {
        u(values.size());
        for(auto v:values) u(static_cast<std::uint64_t>(v));
        return *this;
    }
    Pack &d(const D &v) {
        data.insert(data.end(),v.begin(),v.end()); return *this;
    }
    D finish() const {return digest(data);}
};
struct Reader {
    const B &b;
    size_t pos=0;
    std::uint64_t word(size_t n=8) {
        require(n<=8 && n<=b.size()-pos,"short");
        std::uint64_t x=0;
        while (n--) x=(x<<8)|b[pos++];
        return x;
    }
    D hash() {
        D d{};
        for (auto &c:d) c=word(1);
        return d;
    }
    V floats(size_t n,int maxval=8) {
        V v;
        while(n--) {
            float a=std::bit_cast<float>(static_cast<std::uint32_t>(word(4)));
            require(std::isfinite(a) && std::abs(a)<=maxval,"domain");
            v.push_back(static_cast<I>(std::nearbyint(static_cast<double>(a)*Q)));
        }
        return v;
    }
};
int main(int argc,char **argv) {
    try {
        require(argc==2&&std::fegetround()==FE_TONEAREST,"usage");
        B bytes(1<<20);
        std::cin.read(reinterpret_cast<char*>(bytes.data()),bytes.size());
        require(std::cin.eof() && !std::cin.bad(),"length");
        bytes.resize(std::cin.gcount());
        require(hex(digest(bytes))==argv[1],"pin");
        Reader r{bytes};
        require(r.word()==0x4843534e43483031ULL,"magic");
        const auto w=r.word();
        require(w==192||w==1024||w==2048||w==2560,"width");
        const auto release=r.hash(),base=r.hash(),ci=r.hash();
        require(hex(release)=="29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2","release");
        require(release!=D{} && base!=D{} && ci!=D{} && base!=ci,"identity");
        const D enc=digest(B(bytes.begin(),bytes.begin()+80));
        const std::array<std::string,7> ids={"perc","mem","pred","ctrl","verify","act","learn"};
        const auto f0=r.floats(28*(w+1)),f1=r.floats(28*(w+1));
        for(size_t row=0;row<28;row++){
            const auto a=row*(w+1);
            require(std::equal(f0.begin()+a,f0.begin()+a+w+1,f1.begin()+a)==(row!=8),"edit");
        }
        for(int t=0;t<4;t++) {
            auto x=r.floats(32,1),h=r.floats(w);
            V expected;
            for(int i=0;i<28;i++) expected.push_back(std::bit_cast<I>(r.word()));
            const auto in=Pack("hepta.neuron.shared-encoder.input.q24.v1").q(x).finish();
            const auto out=Pack("hepta.neuron.shared-encoder.feature.q24.v1").q(h).finish();
            require(r.hash()==in && r.hash()==out,"features");
            const auto gen=t/2+1;
            const auto &matrix=(gen==1?f0:f1);
            for(size_t cell=0;cell<ids.size();cell++){
                const auto id="cell:"+ids[cell];
                V weights(6*w),bias(6),scores;
                bias[5]=Q;
                for(size_t j=0;j<4;j++){
                    const auto pos=(4*cell+j)*(w+1);
                    bias[j]=matrix[pos+w];
                    std::copy_n(matrix.begin()+pos,w,weights.begin()+j*w);
                }
                for(size_t j=0;j<6;j++) {
                    __int128 sum=__int128(bias[j])*Q;
                    for(size_t i=0;i<w;i++) sum+=__int128(h[i])*weights[j*w+i];
                    const auto y=sum/Q;
                    require(y>=-8*Q && y<=8*Q,"output");
                    scores.push_back(static_cast<I>(y));
                    if(j<4) require(y==expected[cell*4+j],"score");
                }
                require(scores[4]==0 && scores[5]==Q && scores[5]>0,"abstain");
                D head=Pack("hepta.neuron.cell-head.v1").id(id).u(gen).d(enc).u(w)
                    .u(4).u(0).q(weights).q(bias).finish();
                require(r.hash()==head,"head");
                V logits(scores.begin(),scores.begin()+4);
                Pack action("hepta.neuron.cell-head.action.v1");
                action.id(id).u(gen).d(enc).d(head).d(in).d(out).q(logits).u(scores[4]).u(scores[5]);
                action.data.push_back(scores[5]>0);
                require(r.hash()==action.finish(),"action");
            }
        }
        require(r.pos==bytes.size(),"trailing");
        std::cout<<"verified "<<w<<" 4 28 112 64\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr<<e.what()<<'\n'; return 1;
    }
}
