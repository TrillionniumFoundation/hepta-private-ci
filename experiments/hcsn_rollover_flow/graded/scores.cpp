// Reuse the actual late-read implementation, one fresh cell per station.
#define main grade_self_test
#include "chain.cpp"
#undef main
#include <vector>
#include <array>
#include <cstdlib>

int main(int argc,char**argv){
    if(std::numeric_limits<Real>::digits<64 || fread(table,8,4096*8,stdin)!=4096*8)return 2;
    std::vector<double> in;
    double a;
    while(fread(&a,8,1,stdin)==1)in.push_back(a);
    int count=int(in.size());
    std::vector<std::array<double,4>> out(count);
    if(count==0||count>25000||argc!=2)return 3;
    int n=std::atoi(argv[1]);
    if(n<1||n>depth)return 4;
    #pragma omp parallel for schedule(dynamic,8)
    for(int j=0;j<count;j++){
        uint64_t state=0x451fc101283ULL;
        // Each lane has exactly the same two fixed offsets at each station.
        auto sign=[&](){
            state=state*6364136223846793005ULL+1442695040888963407ULL;
            return state>>63 ? 1 : -1;
        };
        Real u=in[j],g=1,largest=0;
        Real center=u<-.25L?-.5L:0.L;
        Real max_slope=0;
        for(int i=0;i<n;i++){
            auto [s,ds]=late(u);
            auto [f,df]=receive(s+sign()*1.e-13L,1.L);
            u=f+sign()*4.e-11L;
            g*=ds*df;
            max_slope=std::max(max_slope,std::abs(ds*df-1));
            largest=std::max(largest,std::abs(u-center));
        }
        out[j]={double(u),double(g),double(largest),double(max_slope)};
    }
    if(fwrite(out.data(),sizeof(out[0]),out.size(),stdout)!=out.size())return 5;
    return 0;
}
