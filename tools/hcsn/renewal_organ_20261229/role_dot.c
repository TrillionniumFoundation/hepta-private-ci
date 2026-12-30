/* Fixed layout. Each invocation is preceded by the integer range certificate.
   Left shape (n,1024); right (128,1024,8), output (n,1024). */
#include <immintrin.h>
#include <stdint.h>
int dot6x8(const double *restrict left, const double *restrict panel,
           double *restrict result, int n, int threads) {
    if(n<=0 || n>6144 || n%6!=0 || threads<1 || threads>4) return -1;
    #pragma omp parallel for schedule(static) num_threads(threads)
    for(int j=0;j<128;++j) {
        for(int i=0;i<n;i+=6) {
            __m256d x0=_mm256_setzero_pd(),x1=x0,x2=x0,x3=x0,x4=x0,x5=x0;
            __m256d y0=x0,y1=x0,y2=x0,y3=x0,y4=x0,y5=x0;
            const double *a=left+i*1024, *p=panel+j*8192;
            for(int k=0;k<1024;++k) {
                const __m256d w=_mm256_loadu_pd(p+8*k);
                const __m256d v=_mm256_loadu_pd(p+8*k+4);
#define UPDATE(R) do { \
  __m256d f=_mm256_broadcast_sd(a+1024*(R)+k); \
  x##R=_mm256_fmadd_pd(f,w,x##R); y##R=_mm256_fmadd_pd(f,v,y##R); \
} while(0)
                UPDATE(0);UPDATE(1);UPDATE(2);UPDATE(3);UPDATE(4);UPDATE(5);
#undef UPDATE
            }
#define PUT(R) do { \
  _mm256_storeu_pd(result+(i+(R))*1024+8*j,x##R); \
  _mm256_storeu_pd(result+(i+(R))*1024+8*j+4,y##R); \
} while(0)
            PUT(0);PUT(1);PUT(2);PUT(3);PUT(4);PUT(5);
#undef PUT
        }
    }
    return 0;
}
