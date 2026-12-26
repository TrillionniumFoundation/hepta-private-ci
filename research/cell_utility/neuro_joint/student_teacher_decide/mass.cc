// Four whole-panel laws for 48 conditionally independent public observations.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>
#include <gmpxx.h>
#include "../student_teacher_alphabet/rank.hpp"

namespace calculate {
using namespace alphabet;
using Z=mpz_class;
using U=unsigned long;
using Weights=std::array<U,4>;
using Vec=std::vector<Z>;
using Counts=std::vector<Row>;
constexpr U q=1ul<<48;
constexpr int width=360,n=48,N=20825,prior=1728;
constexpr int edges[4]={0,8,32,96};
static_assert(std::numeric_limits<U>::digits>=64);

static Z power(U base,int exponent) {
    Z v;
    mpz_ui_pow_ui(v.get_mpz_t(),base,exponent);
    return v;
}

static Vec paths(const Counts& counts,int m) {
    std::array<Z,n+1> factorial;
    for (int i=0;i<=m;i++) mpz_fac_ui(factorial[i].get_mpz_t(),i);
    Vec out;
    for (const auto& t:counts) {
        auto v=factorial[m];
        for (const int a:t) v/=factorial[a];
        out.push_back(v);
    }
    return out;
}

static void mixture(Vec& coeff,const Counts& terms,const Vec& ways,int m,const Weights& weights,int mul) {
    std::array<std::array<Z,n+1>,4> powers;
    for (int i=0;i<4;i++) {
        powers[i][0]=1;
        for (int j=1;j<=m;j++)
            powers[i][j]=powers[i][j-1]*weights[i];
    }
    Z a,b;
    for (std::size_t i=0;i<terms.size();i++) {
        auto& r=terms[i];
        a=powers[0][r[0]]*powers[1][r[1]];
        b=powers[2][r[2]]*powers[3][r[3]];
        a*=b;
        a*=ways[i];
        mpz_addmul_ui(coeff[i].get_mpz_t(),a.get_mpz_t(),mul);
    }
}

static Vec join(const Vec& first,const Counts& head,const Vec& second,const Counts& tail,int size) {
    Vec out(size);
    for (std::size_t a=0;a<head.size();a++)
        for (std::size_t b=0;b<tail.size();b++) {
            Row total{};
            for (int j=0;j<4;j++) total[j]=head[a][j]+tail[b][j];
            int index=rank(total,4);
            mpz_addmul(out[index].get_mpz_t(),first[a].get_mpz_t(),second[b].get_mpz_t());
        }
    return out;
}

int build(const std::uint64_t* values,std::uint8_t* dst) {
    const Counts all=rows(48,4),block=rows(16,4),pairs=rows(32,4);
    if (all.size()!=N) return 1;
    const Vec ways=paths(all,48),small=paths(block,16);
    std::array<Vec,3> partial;
    std::array<Vec,4> laws;
    for (auto& row:partial) row.resize(block.size());
    for (auto& row:laws) row.resize(all.size());
    Weights independent{},sizes{};
    std::array<std::array<Z,4>,4> moments{};
    for (int k=0;k<3;k++) {
        int count=edges[k+1]-edges[k];
        if (prior%(3*count)!=0) return 2;
        int coeff=prior/(3*count);
        for (int z=edges[k];z<edges[k+1];z++)
            for (int s=0;s<3;s++) {
                Weights w{};
                U total=0;
                for (int a=0;a<4;a++) {
                    auto v=values[(z+96*s)*4+a];
                    if (v>q) return 3;
                    w[a]=v;
                    total+=v;
                    // 9 times every band width divides 1728 exactly.
                    sizes[a]+=v*(coeff/3);
                    if (s==0) independent[a]+=v*coeff;
                }
                if (total!=q || coeff%3!=0) return 4;
                if (s==0) {
                    mixture(partial[k],block,small,16,w,1);
                    mixture(laws[1],all,ways,48,w,coeff);
                }
            }
    }
    auto mid=join(partial[0],block,partial[1],block,int(pairs.size()));
    laws[0]=join(mid,pairs,partial[2],block,N);
    const Z scale=power(prior,n),unit=power(prior*q,n);
    constexpr int widths=8*24*64;
    if (scale%widths!=0) return 5;
    const Z scale_h=scale/widths,scale_o=scale/prior;
    for (int j=0;j<N;j++) {
        laws[0][j]*=scale_h;
        laws[1][j]*=scale_o;
    }
    mixture(laws[2],all,ways,48,independent,1);
    mixture(laws[3],all,ways,48,sizes,1);
    std::memset(dst,0,4*N*width);
    for (int law=0;law<4;law++) {
        Z mass;
        for (int j=0;j<N;j++) {
            const auto& value=laws[law][j];
            if (value<0 || mpz_sizeinbase(value.get_mpz_t(),2)>8*width) return 6;
            mass+=value;
            for (int a=0;a<4;a++)
                mpz_addmul_ui(moments[law][a].get_mpz_t(),value.get_mpz_t(),all[j][a]);
            std::size_t written=0;
            mpz_export(dst+(law*N+j)*width,&written,-1,1,0,0,value.get_mpz_t());
            if (written>width) return 7;
        }
        if (mass!=unit) return 8;
        for (int a=0;a<4;a++) {
            U marginal=law==3?sizes[a]:independent[a];
            if (moments[law][a]*(q*prior)!=unit*marginal*n) return 9;
        }
    }
    return 0;
}
}

extern "C" int distributions(const std::uint64_t* values,int length,std::uint8_t* out,int size) {
    if (!values || !out || length!=288*4 || size!=4*calculate::N*calculate::width) return 10;
    return calculate::build(values,out);
}
