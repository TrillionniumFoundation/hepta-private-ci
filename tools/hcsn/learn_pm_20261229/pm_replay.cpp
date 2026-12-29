// Compare four F32 PRED values in each of the three horizons to long-double sums.
#include <algorithm>
#include <cmath>
extern "C" double audit(const float* memory,const float* weights,const float* output) {
    long double peak=0;
    for(int lane=0;lane<3;++lane){
        for(int arm=0;arm<4;++arm){
            const int state=(arm==1||arm==2)?1:0;
            const int row=std::min(arm,2);
            auto h=memory+(state*3+lane)*1024;
            auto w=weights+(row*3+lane)*1025;
            long double x=w[1024];
            for(int j=0;j<1024;++j)x+=static_cast<long double>(h[j])*w[j];
            const long double diff=std::abs(x-output[4*lane+arm]);
            if(!std::isfinite(diff))return -1;
            peak=std::max(peak,diff);
        }
    }
    return static_cast<double>(peak);
}
