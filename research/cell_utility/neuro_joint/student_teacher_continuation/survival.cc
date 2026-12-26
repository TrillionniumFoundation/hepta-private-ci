// Remaining paid cooperation and a bounded retry value for every effective horizon.
#include "../student_teacher_pollution/worst.cc"

extern "C" int survival(const byte* left,const byte* right,int bytes,std::uint64_t q,
                        int width,std::uint64_t reserve,byte* out,int length) {
    try {
        const std::uint16_t one=1;
        constexpr word G=1000000000000ULL;
        check(*reinterpret_cast<const byte*>(&one)==1);
        check(left && right && out && q<=D && bytes==int(sizeof(word)*(2*R+1)));
        check(width>=1 && width<=L && reserve<=G && length==int(62*sizeof(word)));
        // S * reserve may exceed 128 bits. Both pieces below fit.
        const word v=(S/G)*reserve+((S%G)*reserve)/G;
        Kernel a(left,false),b(right,false);
        Prob values(width,0);
        std::array<word,62> history{};
        for(int n=1;n<=61;n++){
            Prob extended(R,values[0]);
            extended.insert(extended.end(),values.begin(),values.end());
            const auto u=a.multiply(extended,2*R,width);
            const auto w=b.multiply(extended,2*R,width);
            const word top=values[0];
            const word benefit=n==32?S-v:S;
            for(int j=0;j<width;j++)
                values[j]=benefit+blend(std::max(u[j],w[j]),top,q);
            for(int j=1;j<width;j++) check(values[j]<=values[j-1]);
            history[n]=values[0]+(n>=32?v:0);
            check(history[n]<=word(n)*S);
        }
        std::memcpy(out,history.data(),history.size()*sizeof(word));
        return 0;
    } catch (...) {return 1;}
}
