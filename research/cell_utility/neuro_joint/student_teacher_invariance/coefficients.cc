// Sum the prefix paths indexed by their four separators and their uniform initial teacher.
#include <array>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>
namespace {
using u16=std::uint16_t;
using u64=std::uint64_t;
using Wide=__uint128_t;
using Hist=std::array<int,5>;
using Word=std::array<u64,7>;
constexpr int M=132;
static_assert(sizeof(Word)==56);
struct Branch {
    u16 teacher_offset;
    std::array<u16,5> next;
};
void check(bool flag){if(!flag) throw std::runtime_error("coefficient bound");}
int choose(int n,int k){
    if(n<k) return 0;
    int x=1;
    for(int j=1;j<=k;j++) x=x*(n+1-j)/j;
    return x;
}
int rank(const Hist& hist){
    int sum=0,x=0;
    for(int j=0;j<4;j++){
        sum+=hist[j];
        x+=choose(sum+j,j+1);
    }
    return x;
}
std::vector<Branch> layer(int t){
    const int target=choose(t+5,4);
    std::vector<Branch> branches;
    for(int d=0;d<=t;d++) for(int c=0;c<=d;c++)
      for(int b=0;b<=c;b++) for(int a=0;a<=b;a++){
        Hist h{a,b-a,c-b,d-c,t-d};
        check(rank(h)==int(branches.size()));
        Branch row{};
        row.teacher_offset=u16((t+h[1]+2*h[2]+3*h[3]+6*h[4])%M);
        for(int j=0;j<5;j++){
            h[j]++;
            const int index=rank(h);
            check(index>=0 && index<target && index<65536);
            row.next[j]=u16(index);
            h[j]--;
        }
        branches.push_back(row);
      }
    check(int(branches.size())==choose(t+4,4));
    return branches;
}
void accumulate(Word& y,const Word& x,u64 multiplier){
    Wide carry=0;
    for(int j=0;j<7;j++){
        const Wide sum=Wide(x[j])*multiplier+y[j]+carry;
        carry=sum>>64;
        y[j]=u64(sum);
    }
    check(!carry);
}
}

extern "C" int coefficients(const u16* terms,int length,int n,u64* results,int width){
    try {
        check(terms && length==M*5 && n>=1 && n<=32 && results);
        const int count=choose(n+4,4);
        check(width==7*count);
        for(int j=0;j<M;j++){
            int sum=0;
            for(int k=0;k<5;k++) sum+=terms[j*5+k];
            check(sum>0 && sum<=6150);
        }
        std::vector<std::vector<Branch>> stages;
        for(int t=0;t<n;t++) stages.push_back(layer(t));
        std::vector<Word> now(count),later(count),summary(count);
        for(int actor=0;actor<M;actor++){
            now[0]=Word{1};
            for(int t=0;t<n;t++){
                const auto& branches=stages[t];
                std::memset(later.data(),0,choose(t+5,4)*sizeof(Word));
                for(std::size_t h=0;h<branches.size();h++){
                    const auto& x=now[h];
                    if(!(x[0]|x[1]|x[2]|x[3]|x[4]|x[5]|x[6])) continue;
                    const auto& q=branches[h];
                    const int teacher=(actor+q.teacher_offset)%M;
                    for(int j=0;j<5;j++){
                        const auto w=terms[5*teacher+j];
                        if(w) accumulate(later[q.next[j]],x,w);
                    }
                }
                now.swap(later);
            }
            for(int j=0;j<count;j++) accumulate(summary[j],now[j],1);
        }
        std::memcpy(results,summary.data(),sizeof(Word)*count);
        return 0;
    } catch(...) {return 1;}
}
