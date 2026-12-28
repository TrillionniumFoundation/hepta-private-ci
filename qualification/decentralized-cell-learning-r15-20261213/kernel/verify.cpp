// Independent host comparisons. No lookup table or all-frame buffer.
#include <algorithm>
#include <array>
#include <cstdint>

using Word = uint32_t;
using Arbiter = Word (*)(Word);

static Word better(Word a, Word b, Word wa, Word wb) {
    return wa > wb || (wa == wb && a < b) ? a : b;
}

extern "C" Word plain(Word x) {
    const Word i=x&255, j=(x>>8)&255, k=x>>16;
    if (i>=243 || j>=243 || k>=243) return 255;
    const Word a=i/9, b=j/9, c=k/9;
    const Word u=2*(i%9)+1, v=2*(j%9)+1, w=2*(k%9)+1;
    if (a==b) return better(a,c,u+v,w);
    if (b==c) return better(a,b,u,v+w);
    if (c==a) return better(c,b,w+u,v);
    return better(better(a,b,u,v),c,std::max(u,v),w);
}

extern "C" void words(Arbiter f, const Word* in, uint8_t* out, Word n, Word passes) {
    for (Word k=0;k<passes;++k)
        for (Word i=0;i<n;++i) out[i]=static_cast<uint8_t>(f(in[i]));
}

extern "C" void triples(Arbiter f, const uint8_t* in, uint8_t* out, Word n, Word passes) {
    for (Word k=0;k<passes;++k)
        for (Word i=0;i<n;++i) {
            const auto p=in+3*i;
            const Word x=Word(p[0])|(Word(p[1])<<8)|(Word(p[2])<<16);
            out[i]=static_cast<uint8_t>(f(x));
        }
}

// 27 dense independent bins in both representations, including all ties.
extern "C" int audit(Arbiter divide, Arbiter multiply, uint64_t* counts) {
    for (Word x=0;x<(1u<<24);++x) {
        const Word b[3]={x&255,(x>>8)&255,x>>16};
        Word expected=255;
        if (*std::max_element(b,b+3)<243) {
            std::array<Word,27> integer{};
            std::array<double,27> real{};
            for (Word v:b) {
                integer[v/9]+=2*(v%9)+1;
                real[v/9]+=(0.5+v%9)/9.0;
            }
            const auto win=std::max_element(integer.begin(),integer.end());
            expected=static_cast<Word>(win-integer.begin());
            const auto baseline=std::max_element(real.begin(),real.end());
            if (expected!=static_cast<Word>(baseline-real.begin())) return 1;
            const auto ties=std::count(integer.begin(),integer.end(),*win);
            ++counts[ties];
            ++counts[0];
        } else ++counts[4];
        if (expected!=plain(x)) return 2;
        if (expected!=divide(x)) return 3;
        if (expected!=multiply(x)) return 4;
    }
    constexpr Word edges[]={0,1,8,9,233,242,243,255};
    for (Word top=1;top<=255;++top)
        for (Word i:edges) for (Word j:edges) for (Word k:edges) {
            Word x=(top<<24)|(k<<16)|(j<<8)|i;
            if (plain(x)!=255 || divide(x)!=255 || multiply(x)!=255) return 5;
            ++counts[5];
        }
    return 0;
}
