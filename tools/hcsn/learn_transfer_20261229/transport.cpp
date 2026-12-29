// Four numerical references per lane from long-double reductions, with no NumPy kernels.
#include <algorithm>
#include <cmath>
extern "C" double proof(const float* h,const float* w,const float* pred,int n,int lanes){
    if((n!=1024 && n!=2048 && n!=2560)||lanes!=84)return -1;
    const int mode[4]{0,1,1,0};
    const int row[4]{0,1,2,2};
    long double peak=0;
    for(int i=0;i<lanes;++i)for(int r=0;r<4;++r){
        auto v=h+(mode[r]*lanes+i)*n;
        auto u=w+(row[r]*lanes+i)*(n+1);
        long double value=u[n];
        for(int j=0;j<n;++j)value+=static_cast<long double>(v[j])*u[j];
        auto delta=std::abs(value-pred[i*4+r]);
        if(!std::isfinite(delta))return -1;
        peak=std::max(delta,peak);
    }
    return static_cast<double>(peak);
}
