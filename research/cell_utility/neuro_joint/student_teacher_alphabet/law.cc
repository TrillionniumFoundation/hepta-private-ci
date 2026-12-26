// Exact probability numerators on Q48 input weights. Every mixture has one common denominator.
#include <algorithm>
#include <array>
#include <cstdint>
#include <limits>
#include <gmpxx.h>
#include "rank.hpp"

using namespace alphabet;
using Law = std::vector<mpz_class>;
using Letter = std::array<unsigned long,4>;
constexpr unsigned long scale=1ul<<48;
static_assert(std::numeric_limits<unsigned long>::digits>=64);
constexpr int prior=576;
constexpr int endpoints[]={0,8,32,96};
constexpr int bytes=352;

static mpz_class power(unsigned long value,int n) {
    mpz_class out;
    mpz_ui_pow_ui(out.get_mpz_t(),value,n);
    return out;
}

struct Transitions {
    int d;
    std::array<std::vector<Row>,48> states,next;
    explicit Transitions(int n,int dim):d(dim) {
        for (int j=0;j<=n;j++) {
            states[j]=rows(j,d);
            for (auto current:states[j]) {
                Row dest{};
                for (int i=0;i<d;i++) {
                    current[i]++;
                    dest[i]=rank(current,d);
                    current[i]--;
                }
                next[j].push_back(dest);
            }
        }
    }
    Law multiply(const Law& source,int j,const Letter& p) const {
        Law dest(states[j+1].size());
        for (std::size_t h=0;h<source.size();h++) {
            for (int i=0;i<d;i++)
                if (p[i]) mpz_addmul_ui(dest[next[j][h][i]].get_mpz_t(),source[h].get_mpz_t(),p[i]);
        }
        return dest;
    }
    Law extend(Law initial,int begin,int end,const Letter& p) const {
        for (int j=begin;j<end;j++) initial=multiply(initial,j,p);
        return initial;
    }
    Law combine(const Law& one,const Law& two,int j) const {
        Law dest(states[j*2].size());
        for (std::size_t x=0;x<one.size();x++)
            for (std::size_t y=0;y<two.size();y++) {
                Row together{};
                for (int i=0;i<d;i++) together[i]=states[j][x][i]+states[j][y][i];
                mpz_addmul(dest[rank(together,d)].get_mpz_t(),one[x].get_mpz_t(),two[y].get_mpz_t());
            }
        return dest;
    }
};

extern "C" int table(int per,int d,int split,int count,const std::uint64_t* values,
                     std::uint64_t* mantissa,std::uint16_t* shift,std::uint8_t* binary) {
    if (per<1 || per>16 || d<2 || d>4 || split<1 || split>=d) return 1;
    const int n=per*3-1;
    if (count!=alphabet::size(n,d)) return 2;
    const auto factor=power(prior,n);
    const mpz_class denominator=3*power(scale*prior,n);
    const Transitions transitions(n,d);
    std::array<Letter,96> law{};
    Letter independent{};
    std::array<Law,3> mixtures;
    for (int k=0;k<3;k++) {
        const int width=endpoints[k+1]-endpoints[k];
        mixtures[k].resize(alphabet::size(per,d));
        for (int z=endpoints[k];z<endpoints[k+1];z++) {
            unsigned long sum=0;
            for (int j=0;j<d;j++) {
                const auto v=values[z*d+j];
                if (v>scale) return 3;
                sum+=v;
                law[z][j]=v;
                independent[j]+=v*(prior/(3*width));
            }
            if (sum!=scale) return 3;
            auto row=transitions.extend({1},0,per,law[z]);
            for (std::size_t h=0;h<row.size();h++) mixtures[k][h]+=row[h];
        }
    }
    const auto iid=transitions.extend({1},0,n,independent);
    std::fill(binary,binary+96*(n+1)*bytes,std::uint8_t(0));
    for (int k=0;k<3;k++) {
        const int a=(k+1)%3,b=(k+2)%3;
        const int choices=(endpoints[a+1]-endpoints[a])*(endpoints[b+1]-endpoints[b]);
        if (factor%choices!=0) return 4;
        const mpz_class weight=factor/choices;
        const auto others=transitions.combine(mixtures[a],mixtures[b],per);
        for (int z=endpoints[k];z<endpoints[k+1];z++) {
            auto hidden=transitions.extend(others,per*2,n,law[z]);
            auto same=transitions.extend({1},0,n,law[z]);
            Law coarse(n+1);
            mpz_class total=0,high=0,value=0;
            for (int h=0;h<count;h++) {
                int flag=0;
                for (int i=split;i<d;i++) flag+=transitions.states[n][h][i];
                value=same[h]*factor+hidden[h]*weight+iid[h];
                if (value<=0) return 5;
                coarse[flag]+=value;
                total+=value;
                const int bits=int(mpz_sizeinbase(value.get_mpz_t(),2)),drop=std::max(0,bits-64);
                if (bits>bytes*8) return 6;
                mpz_fdiv_q_2exp(high.get_mpz_t(),value.get_mpz_t(),drop);
                mantissa[h*96+z]=high.get_ui();
                shift[h*96+z]=std::uint16_t(drop);
            }
            if (total!=denominator) return 7;
            for (int j=0;j<=n;j++) {
                if (mpz_sizeinbase(coarse[j].get_mpz_t(),2)>bytes*8) return 8;
                std::size_t written=0;
                mpz_export(binary+bytes*(z*(n+1)+j),&written,-1,1,0,0,coarse[j].get_mpz_t());
            }
        }
    }
    return 0;
}
