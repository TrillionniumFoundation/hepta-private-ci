// Scalar long-double reconstruction of four PRED readouts per lane.
#include <algorithm>
#include <cmath>
extern "C" double observe(const float* hidden,const float* weights,const float* pred) {
    static constexpr int acts[]{0,1,1,0};
    static constexpr int heads[]{0,1,2,2};
    long double peak=0.;
    for(int i=0;i<21;++i)for(int k=0;k<4;++k) {
        auto v=hidden+(acts[k]*21+i)*1024;
        auto w=weights+(heads[k]*21+i)*1025;
        long double value=w[1024];
        for(int j=0;j<1024;++j)value+=static_cast<long double>(w[j])*v[j];
        auto diff=std::abs(value-pred[4*i+k]);
        if(!std::isfinite(diff))return -1;
        peak=std::max(peak,diff);
    }
    return static_cast<double>(peak);
}
