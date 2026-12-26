// Bounded 512-bit polynomial recurrence for the published 132-teacher, 32-event law.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <limits>

namespace teacher {
using U=std::uint64_t;
using W=unsigned __int128;
constexpr int people=132,steps=32,nlimbs=8,size=steps+1,total=24576;
constexpr int rates[4]={0,1,2,4};
constexpr int symbols[5]={0,1,2,3,6};
using State=std::array<U,nlimbs>;
using Poly=std::array<State,size>;
using Pool=std::array<Poly,people>;
static_assert(std::numeric_limits<U>::digits==64 && sizeof(W)==16);

static bool add(State& dest,const State& source,int multiplier,int limbs) {
    U carry=0;
    for (int j=0;j<limbs;j++) {
        const W v=W(source[j])*unsigned(multiplier)+dest[j]+carry;
        dest[j]=U(v);
        carry=U(v>>64);
    }
    return carry==0;
}

int run(const std::uint8_t* shapes,int z,U* out) {
    if (z<0 || z>=96 || !shapes || !out) return 1;
    int next[people][5],amount[people][5];
    for (int i=0;i<people;i++) {
        int count=0,remain=total;
        for (int j=0;j<4;j++) {
            const int n=shapes[i*4+j];
            count+=n;
            amount[i][j]=n*(4096-(16-rates[j])*z);
            remain-=amount[i][j];
        }
        if (count!=6 || remain<0 || remain>total) return 2;
        amount[i][4]=remain;
        for (int j=0;j<5;j++) next[i][j]=(i+symbols[j]+1)%people;
    }
    Pool first{},second{};
    Pool* live=&first;
    Pool* future=&second;
    for (auto& row:*live) row[0][0]=1;
    State power{};
    power[0]=people;
    for (int step=1;step<=steps;step++) {
        // 132 < 2^8 and total < 2^15.
        const int limbs=(8+15*step+63)/64;
        if (limbs<1 || limbs>nlimbs) return 3;
        std::memset(future,0,sizeof(*future));
        for (int i=0;i<people;i++) {
            const auto& row=(*live)[i];
            for (int j=0;j<5;j++) {
                const int coef=amount[i][j];
                if (!coef) continue;
                auto& dest=(*future)[next[i][j]];
                const int hit=(j==4);
                for (int count=0;count<step;count++)
                    if (!add(dest[count+hit],row[count],coef,limbs)) return 4;
            }
        }
        State product{};
        if (!add(product,power,total,limbs)) return 5;
        power=product;
        std::swap(live,future);
    }
    State sum{};
    for (int j=0;j<size;j++) {
        State value{};
        for (int i=0;i<people;i++)
            if (!add(value,(*live)[i][j],1,nlimbs)) return 6;
        if (!add(sum,value,1,nlimbs)) return 7;
        std::copy(value.begin(),value.end(),out+j*nlimbs);
    }
    return sum==power ? 0 : 8;
}
}

extern "C" int hist(const std::uint8_t* shapes,int shape_length,int start,int count,
                    std::uint64_t* words,int word_length) {
    using namespace teacher;
    if (shape_length!=people*4 || !words || count<1 || count>96 ||
        start<0 || start>96-count || word_length!=count*size*nlimbs) return 9;
    for (int i=0;i<count;i++) {
        const int status=run(shapes,start+i,words+i*size*nlimbs);
        if (status) return status;
    }
    return 0;
}
