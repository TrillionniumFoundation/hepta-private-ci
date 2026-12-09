#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>

// Inputs are exact integer numerators. All transitions have 200 equally likely draws.
using Count = std::uint64_t;
using Wide = unsigned __int128;
struct Value { Wide mse; Count work; };
struct Edge { int cell; unsigned weight; };
using Edges = std::vector<Edge>;

static Edges proposals(int editor, int cell) {
    unsigned counts[25]{};
    for (int a=0; a<10; ++a) for (int b=0; b<10; ++b) for (int sign=0; sign<2; ++sign) {
        const int axis = a > 2*(editor/5);
        const int jump = 1 + (b>2*(editor%5));
        const int coord = axis ? cell%5 : cell/5;
        int low=coord-jump, high=coord+jump;
        if (low<0) low=high;
        if (high>=5) high=low;
        const int delta=(sign ? high : low)-coord;
        ++counts[cell+delta*(axis ? 1 : 5)];
    }
    Edges result;
    for (int i=0; i<25; ++i) if (counts[i]) result.push_back({i,counts[i]});
    return result;
}

extern "C" void compute(const Count* mse, const Count* adapt, const Count* feedback,
                        const unsigned char* shortcut, const unsigned char* prefer, Count* result) {
    for (int editor=0; editor<25; ++editor) {
        Edges moves[25];
        for(int x=0;x<25;++x) moves[x]=proposals(editor,x);
        for (int policy=0;policy<68;++policy) {
            Value old[2][25]{}, now[2][25]{};
            Count previous_scale=1;
            for (int bit=0;bit<2;++bit)
                for(int x=0;x<25;++x) old[bit][x]={mse[x],0};
            for (int depth=2;depth>=0;--depth) {
                const Count scale=200*previous_scale;
                for (int x=0;x<25;++x) {
                    Value go{0,(depth==0 ? feedback[x]*scale : 0)};
                    for(const auto& edge:moves[x]) {
                        const int y=edge.cell;
                        const int win=prefer[25*x+y];
                        const auto& future=old[win][win ? y : x];
                        go.mse+=edge.weight*future.mse;
                        go.work+=edge.weight*(future.work+(adapt[y]+feedback[y]+1)*previous_scale);
                    }
                    for(int bit=0;bit<2;++bit) {
                        const bool dynamic=policy>=4;
                        const bool cont=dynamic ? ((policy-4)>>(2*depth+bit))&1 : depth<policy;
                        now[bit][x]=cont ? go : Value{Wide(mse[x])*scale,0};
                        if(dynamic) now[bit][x].work+=2*scale;
                    }
                }
                for(int b=0;b<2;++b) std::copy_n(now[b],25,old[b]);
                previous_scale=scale;
            }
            Value value{};
            for(int x:{14,22}) {
                const auto& v=old[shortcut[x]][x];
                value.mse+=v.mse;
                value.work+=v.work+previous_scale*adapt[x];
            }
            const int idx=3*(editor*68+policy);
            result[idx]=static_cast<Count>(value.mse);
            result[idx+1]=static_cast<Count>(value.mse>>64);
            result[idx+2]=value.work;
        }
    }
}
