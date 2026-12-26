// Reuse the verified packed convolution. A smaller threshold shortens the monitoring window.
#include "../student_teacher_pollution/worst.cc"
extern "C" int lifetime(const byte* left,const byte* right,int bytes,std::uint64_t q,
                        int width,int horizon,byte* out) {
    try {
        const std::uint16_t one=1;
        check(*reinterpret_cast<const byte*>(&one)==1);
        check(left && right && out && q<=D && bytes==int(sizeof(word)*(2*R+1)));
        check(width>=1 && width<=L && horizon>=1 && horizon<=N);
        Kernel a(left,false),b(right,false);
        Prob values(width,0);
        for(int step=0;step<horizon;step++){
            Prob extended(R,values[0]);
            extended.insert(extended.end(),values.begin(),values.end());
            auto u=a.multiply(extended,2*R,width);
            auto w=b.multiply(extended,2*R,width);
            const word cap=values[0];
            for(int j=0;j<width;j++) values[j]=S+blend(std::max(u[j],w[j]),cap,q);
            check(values[0]<=S*word(step+1));
            for(int j=1;j<width;j++) check(values[j]<=values[j-1]);
        }
        std::memcpy(out,&values[0],sizeof(word));
        return 0;
    } catch (...) {return 1;}
}
