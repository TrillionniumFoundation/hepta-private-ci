// A trigger at step t has a prescribed conditional success probability. Adversaries
// may prefer to wait. Only steps attainable from an actual complete T are legal.
#include "../student_teacher_pollution/worst.cc"

namespace {
constexpr word G=1000000000000ULL;
struct Action {
    std::uint16_t offset;
    std::uint16_t second;
};
static_assert(sizeof(Action)==4);

std::uint64_t dynamic(const byte* policy,const byte* left,const byte* right,
                      const byte* support,const std::uint64_t* gates,int m,
                      std::uint64_t q,Action* witness) {
    Kernel a(left,true),b(right,true);
    check(support[2*R]==1 && q<=D && m>0 && m<=M && gates[0]==0);
    for(int i=0;i<=m;i++) check(gates[i]<=G);
    for(int i=0;i<=2*R;i++) {
        word x=0,y=0;
        std::memcpy(&x,left+i*sizeof(word),sizeof(word));
        std::memcpy(&y,right+i*sizeof(word),sizeof(word));
        check(support[i]<=1 && std::max(x,y)<=word(support[i])*S);
    }
    Prob future(W,0);
    for(int j=0;j<W;j++){
        const int z=policy[m*W+j];
        check(z<=2);
        if(z==2) future[j]=gates[m];
    }
    for(int t=m-1;t>=0;t--) {
        const word trigger=gates[t+1];
        Prob extended(R,0);
        extended.insert(extended.end(),future.begin(),future.end());
        extended.insert(extended.end(),R,trigger);
        auto x=a.multiply(extended,2*R,W);
        auto y=b.multiply(extended,2*R,W);
        std::array<int,W> order;
        for(int j=0;j<W;j++) order[j]=j;
        std::sort(order.begin(),order.end(),[&](int i,int j){
            return future[i]!=future[j] ? future[i]>future[j] : i<j;
        });
        Prob now(W,0);
        for(int j=0;j<W;j++){
            auto& record=witness[t*W+j];
            record={2*R,0};
            int z=policy[t*W+j];
            check(z<=2);
            if(z==2) now[j]=gates[t];
            if(z!=1) continue;
            check(j>0 && j<R);
            word peak=trigger;
            // +2K always proposes. Try every strictly better destination in order.
            for(int u:order) {
                if(future[u]<=peak) break;
                if(support[R+u-j]){
                    peak=future[u];
                    record.offset=std::uint16_t(R+u-j);
                    break;
                }
            }
            record.second=std::uint16_t(y[j]>x[j]);
            now[j]=blend(std::max(x[j],y[j]),peak,q);
            check(now[j]<=G);
        }
        future.swap(now);
    }
    return std::uint64_t(future[K]);
}

// Lower bounds on the probability of first suggesting at each t. The adversary is
// fixed and allowed to observe the score before choosing both the kernel and jump.
void propagate(const byte* policy,const byte* left,const byte* right,
               const byte* support,int m,std::uint64_t q,
               const Action* witness,word* hit) {
    Kernel a(left,false),b(right,false);
    check(m>0 && m<=M && q<=D);
    Prob v(W,0);
    v[K]=S;
    for(int t=0;t<=m;t++){
        Prob u(W,0),w(W,0),extra(W+2*R,0);
        for(int j=0;j<W;j++){
            int z=policy[t*W+j];
            check(z<=2);
            if(z==2) hit[t]+=v[j];
            if(z!=1 || t==m) continue;
            const auto r=witness[t*W+j];
            check(r.offset<=2*R && support[r.offset] && r.second<2);
            (r.second?w:u)[j]=v[j];
            extra[j+r.offset]+=v[j];
        }
        if(t==m) break;
        const auto x=a.multiply(u,0,W+2*R);
        const auto y=b.multiply(w,0,W+2*R);
        for(int j=R;j<W+2*R;j++){
            // Floor both nonnegative terms and avoid a 146-bit product.
            auto weighted=[](word value,word numerator) {
                return value/D*numerator+(value%D)*numerator/D;
            };
            word z=weighted(x[j]+y[j],D-q)+weighted(extra[j],q);
            check(z<=S);
            if(j<R+W) v[j-R]=z;
            else hit[t+1]+=z;
        }
    }
    word total=0;
    for(int t=0;t<=m;t++) total+=hit[t];
    check(total<=S && hit[0]==0);
}
}

extern "C" int solve_risk(const byte* policy,int size,const byte* left,const byte* right,
                          int count,const byte* support,int support_len,const std::uint64_t* gates,
                          int m,std::uint64_t q,Action* path,int length,
                          std::uint64_t* result,word* distribution) {
    try {
        const std::uint16_t one=1;
        check(*reinterpret_cast<const byte*>(&one)==1);
        check(policy && left && right && gates && support && path && result && distribution);
        check(size==(M+1)*W && count==int(sizeof(word)*(2*R+1)) && support_len==2*R+1);
        check(m>=1 && m<=M && length==m*W);
        std::fill(distribution,distribution+m+1,word(0));
        *result=dynamic(policy,left,right,support,gates,m,q,path);
        propagate(policy,left,right,support,m,q,path,distribution);
        return 0;
    } catch(...) {return 1;}
}
