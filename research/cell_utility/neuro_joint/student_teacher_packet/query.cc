// Pointwise integer likelihoods. This route uses multinomial powers, not the full forward recurrence.
#include <algorithm>
#include <array>
#include <cstdint>
#include <gmpxx.h>
#include <limits>
#include <vector>
#include "../student_teacher_alphabet/rank.hpp"

namespace request {
using namespace alphabet;
constexpr int bands[4]={0,8,32,96};
constexpr unsigned long unit=1ul<<48;
constexpr unsigned long prior=576;
constexpr int states=19600;
using Letter=std::array<unsigned long,4>;
using Law=std::vector<mpz_class>;
static_assert(std::numeric_limits<unsigned long>::digits>=64);

static mpz_class power(unsigned long base,int n) {
    mpz_class result;
    mpz_ui_pow_ui(result.get_mpz_t(),base,n);
    return result;
}

struct Lookup {
    const mpz_class scale=power(prior,47);
    const mpz_class total=3*power(unit*prior,47);
    const std::vector<Row> selected=rows(47,4);
    const std::vector<Row> own=rows(15,4);
    std::array<mpz_class,48> factorial;
    std::array<Letter,96> probabilities{};
    Letter independent{};
    std::array<Law,96> own_law;
    std::array<Law,3> outside;
    std::array<int,96> group{};

    mpz_class coefficient(const Row& bins,int n) const {
        mpz_class paths=factorial[n];
        for (int v:bins) paths/=factorial[v];
        return paths;
    }
    mpz_class mass(const Letter& row,const Row& bins,const mpz_class& coefficient) const {
        mpz_class result=coefficient;
        for (int i=0;i<4;i++)
            if (bins[i]) result*=power(row[i],bins[i]);
        return result;
    }
    void populate(const std::uint64_t* values) {
        for (int i=0;i<=47;i++) mpz_fac_ui(factorial[i].get_mpz_t(),i);
        const auto block=rows(16,4);
        std::array<Law,3> mixed;
        for (int k=0;k<3;k++) {
            mixed[k].resize(block.size());
            const int width=bands[k+1]-bands[k];
            for (int z=bands[k];z<bands[k+1];z++) {
                group[z]=k;
                for (int j=0;j<4;j++) {
                    const auto v=values[z*4+j];
                    probabilities[z][j]=v;
                    independent[j]+=v*(prior/(3*width));
                }
                for (const auto& t:own)
                    own_law[z].push_back(mass(probabilities[z],t,coefficient(t,15)));
                for (std::size_t i=0;i<block.size();i++)
                    mixed[k][i]+=mass(probabilities[z],block[i],coefficient(block[i],16));
            }
        }
        for (int k=0;k<3;k++) {
            auto& result=outside[k];
            result.resize(alphabet::size(32,4));
            const int a=(k+1)%3,b=(k+2)%3;
            for (std::size_t i=0;i<block.size();i++)
                for (std::size_t j=0;j<block.size();j++) {
                    Row joined{};
                    for (int t=0;t<4;t++) joined[t]=block[i][t]+block[j][t];
                    mpz_addmul(result[rank(joined,4)].get_mpz_t(),mixed[a][i].get_mpz_t(),
                               mixed[b][j].get_mpz_t());
                }
        }
    }

    void memory(std::uint64_t* out) const {
        auto integer=[&](const mpz_class& n) {
            out[0]++;
            out[1]+=mpz_size(n.get_mpz_t())*sizeof(mp_limb_t);
            out[2]+=std::uint64_t(n.get_mpz_t()->_mp_alloc)*sizeof(mp_limb_t);
        };
        std::fill(out,out+5,0);
        out[3]=sizeof(*this)+sizeof(Row)*(selected.capacity()+own.capacity());
        out[4]=sizeof(mp_limb_t);
        integer(scale);
        integer(total);
        for (const auto& v:factorial) integer(v);
        auto stored=[&](const Law& values) {
            out[3]+=sizeof(mpz_class)*values.capacity();
            for (const auto& v:values) integer(v);
        };
        for (auto& law:own_law) stored(law);
        for (auto& law:outside) stored(law);
    }

    int evaluate(int key,std::uint64_t* high,std::uint16_t* shifts,mpz_class* audit,std::uint64_t& terms) const {
        const auto& t=selected[key];
        const auto ways=coefficient(t,47);
        const auto iid=mass(independent,t,ways);
        std::array<int,816> use{},other{};
        int valid=0;
        for (std::size_t i=0;i<own.size();i++) {
            Row remainder{};
            for (int j=0;j<4;j++) remainder[j]=t[j]-own[i][j];
            if (*std::min_element(remainder.begin(),remainder.end())>=0) {
                use[valid]=int(i);
                other[valid]=rank(remainder,4);
                valid++;
            }
        }
        terms+=valid;
        mpz_class combined,normalized;
        for (int z=0;z<96;z++) {
            const int k=group[z],a=(k+1)%3,b=(k+2)%3;
            const int choices=(bands[a+1]-bands[a])*(bands[b+1]-bands[b]);
            const auto& part=outside[k];
            combined=0;
            for (int j=0;j<valid;j++)
                mpz_addmul(combined.get_mpz_t(),own_law[z][use[j]].get_mpz_t(),part[other[j]].get_mpz_t());
            combined*=scale;
            combined/=choices;
            combined+=mass(probabilities[z],t,ways)*scale;
            combined+=iid;
            if (combined<=0 || combined>total) return 4;
            if (audit) audit[z]+=combined;
            const int bits=int(mpz_sizeinbase(combined.get_mpz_t(),2));
            if (bits<1 || bits>2816) return 5;
            const int shift=std::max(0,bits-64);
            mpz_fdiv_q_2exp(normalized.get_mpz_t(),combined.get_mpz_t(),shift);
            high[z]=normalized.get_ui();
            shifts[z]=std::uint16_t(shift);
        }
        return 0;
    }
};
}

extern "C" void* create(const std::uint64_t* input,std::uint64_t* memory) {
    using namespace request;
    for (int z=0;z<96;z++) {
        unsigned long count=0;
        for (int j=0;j<4;j++) {
            const auto v=input[4*z+j];
            if (v>unit || (z>0 && !v)) return nullptr;
            count+=v;
        }
        if (count!=unit) return nullptr;
    }
    auto* object=new Lookup;
    object->populate(input);
    object->memory(memory);
    return object;
}

extern "C" int read_rows(void* handle,int n,const std::uint16_t* keys,std::uint64_t* words,
                         std::uint16_t* shifts,std::uint64_t* metrics) {
    using namespace request;
    if (!handle || n<1 || n>states) return 1;
    const auto& model=*static_cast<Lookup*>(handle);
    bool audit=n==states;
    for (int k=0;k<n;k++) {
        if (int(keys[k])>=states) return 2;
        if (int(keys[k])!=k) audit=false;
    }
    std::array<mpz_class,96> amounts;
    std::uint64_t terms=0;
    for (int k=0;k<n;k++) {
        const int status=model.evaluate(keys[k],words+k*96,shifts+k*96,audit?amounts.data():nullptr,terms);
        if (status) return status;
    }
    if (audit) {
        for (const auto& item:amounts)
            if (item!=model.total) return 6;
        if (terms!=816ul*6545ul) return 7;
    }
    metrics[0]=terms;
    metrics[1]=int(audit);
    return 0;
}

extern "C" void release(void* handle) {
    delete static_cast<request::Lookup*>(handle);
}
