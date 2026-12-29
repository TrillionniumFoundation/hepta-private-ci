// Long-double scalar cross-check of materialized rows, independent of NumPy reduction order.
#include <algorithm>
#include <cmath>
extern "C" double dot(const float* hidden, const float* rows, const float* pred) {
    long double peak=0;
    for(int i=0;i<84;++i) {
        auto row=rows+(i%42)*1025;
        long double result=row[1024];
        for(int j=0;j<1024;++j) result+=static_cast<long double>(hidden[i*1024+j])*row[j];
        auto diff=std::abs(result-pred[i]);
        if(!std::isfinite(diff))return -1;
        peak=std::max(peak,diff);
    }
    return static_cast<double>(peak);
}
