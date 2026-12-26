// Compute every conditional stop target and Bellman node with the native HIA image.
#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using U = std::uint64_t;
using S = std::int64_t;
extern "C" U option_propose(U,U,U,U,U);
extern "C" U option_apply(U,U,U);
extern "C" U option_backup(U,U,U,U,U);

struct Node {
    S mass = 0;
    S payoff[2][2] = {}; // proposal and final sign, only if the final action buys
};
struct Model {
    Node state[128];
    S mass = 0;
};
struct Actions {
    unsigned proposal;
    unsigned buy[2][2];
};
Actions pick[128];

static S iid(int x, int p) {
    S value = 1;
    for (int j=0;j<8;++j) value *= ((x>>j)&1) ? p : 8-p;
    return value;
}
static S observed(int x, int p, int q) {
    S value = 1;
    for (int j=0;j<7;++j) {
        int prob = ((x>>(j+1))&1) ? q : p;
        value *= ((x>>j)&1) ? prob : 16-prob;
    }
    return value;
}
static Model make(int p,int q,int mix) {
    Model law{};
    for (int y=0;y<256;++y) {
        S share = mix ? (8-mix)*iid(y,p)+mix*iid(y,q) : observed(y,p,q);
        law.mass += share;
        for (int k=0;k<=3;++k) {
            int i = (256+y)>>(5-k);
            Node &n = law.state[i];
            n.mass += share;
            for (int t=0;t<2;++t)
                if (pick[i].buy[t][(y>>1)&1]) n.payoff[t][y&1] += share;
        }
    }
    if (law.mass!=(mix ? 134217728 : 536870912)) std::abort();
    return law;
}
int main() {
    static_assert(std::endian::native==std::endian::little);
    for (unsigned k=0;k<=3;++k) {
        for (unsigned i=8u<<k;i<(16u<<k);++i) {
            unsigned a = (i>>(2+k))&1, b = (i>>(1+k))&1, c = (i>>k)&1;
            U q = option_propose(a,b,c,k,std::popcount(i&((1u<<k)-1)));
            if (q>1) return 1;
            pick[i].proposal = q;
            for (unsigned t=0;t<2;++t) for (unsigned d=0;d<2;++d) {
                U z = option_apply(a*b,t,d);
                if (z>1) return 2;
                pick[i].buy[t][d] = z;
            }
        }
    }
    std::vector<Model> laws;
    for (int i=0;i<=16;++i) for (int j=0;j<=16;++j) laws.push_back(make(i,j,0));
    for (int i=0;i<9;++i) for (int j=i+1;j<9;++j) for (int h=1;h<8;++h) laws.push_back(make(i,j,h));
    if (laws.size()!=541) return 3;
    for (int price: {0,1,2,4,8,16,32,48,64,80,96,128,192,256,384,512,1088}) {
        for (const auto& law:laws) {
            std::array<S,6*255> block{};
            unsigned cursor = 0;
            for (S up=64;up<=960;up+=64) for (S down=64;down<=1088;down+=64) {
                for (int flex=0;flex<2;++flex) {
                    S uniform[4] = {};
                    S value[128] = {};
                    for (int k=3;k>=0;--k) {
                        for (int i=8<<k;i<(16<<k);++i) {
                            const Node &n = law.state[i];
                            auto score = [&](unsigned q) {
                                return n.payoff[q][1]*up-n.payoff[q][0]*down;
                            };
                            S gain = flex ? std::max(score(0),score(1)) : score(pick[i].proposal);
                            uniform[k] += gain-price*k*n.mass;
                            S shifted = gain+1088*n.mass;
                            if (k==3) {
                                value[i] = shifted;
                            } else {
                                U result = option_backup(shifted,value[2*i],value[2*i+1],n.mass,price);
                                if (result==~U(0)) return 4;
                                value[i] = result/2;
                            }
                        }
                    }
                    S total = -1088*law.mass;
                    for (int i=8;i<16;++i) total += value[i];
                    block[cursor++] = uniform[0];
                    block[cursor++] = *std::max_element(uniform,uniform+4);
                    block[cursor++] = total;
                }
            }
            if (cursor!=block.size() || std::fwrite(block.data(),sizeof(S),cursor,stdout)!=cursor) return 5;
        }
    }
    return std::fflush(stdout)!=0;
}
