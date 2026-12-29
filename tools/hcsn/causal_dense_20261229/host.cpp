// Dense CPU comparator for machines without optimized BLAS.
// All dot products use increasing coordinate order and FP32 fused multiply-add.
#include <algorithm>
#include <immintrin.h>
#include <vector>

extern "C" int evaluate(const float* x,const float* w,float* y,int n,int d,int c) {
    if (!x || !w || !y || n < 1 || n > 2048 || d < 1 || d > 4096 || c < 1 || c > 4096)
        return -1;
    if (c%16 || n%4){
        for (int i=0;i<n;i++) for (int j=0;j<c;j++){
            float t=0;
            for(int k=0;k<d;k++) t=__builtin_fmaf(x[i*d+k],w[j*d+k],t);
            y[i*c+j]=t;
        }
        return 0;
    }
    #pragma omp parallel
    {
        std::vector<float> packed(d*16);
        #pragma omp for schedule(static)
        for (int j=0;j<c;j+=16) {
            for(int k=0;k<d;k++) for (int t=0;t<16;t++)
                packed[16*k+t]=w[(j+t)*d+k];
            for(int i=0;i<n;i+=4){
                __m256 s[4][2];
                for(auto& r:s) for(auto& a:r) a=_mm256_setzero_ps();
                for(int k=0;k<d;k++){
                    const __m256 a=_mm256_loadu_ps(packed.data()+16*k);
                    const __m256 b=_mm256_loadu_ps(packed.data()+16*k+8);
                    for(int row=0;row<4;row++){
                        __m256 v=_mm256_set1_ps(x[(i+row)*d+k]);
                        s[row][0]=_mm256_fmadd_ps(a,v,s[row][0]);
                        s[row][1]=_mm256_fmadd_ps(b,v,s[row][1]);
                    }
                }
                for(int r=0;r<4;r++) for(int t=0;t<2;t++)
                    _mm256_storeu_ps(y+(i+r)*c+j+8*t,s[r][t]);
            }
        }
    }
    return 0;
}
