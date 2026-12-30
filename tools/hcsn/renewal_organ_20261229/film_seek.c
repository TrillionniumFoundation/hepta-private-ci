/* Subsequence dynamic time warping of variable-length, unit length 20-D frames.
   Python owns every array and validates all offsets and contiguous lengths.
   Score the whole gallery or a query-specific candidate list. */
#include <stdint.h>
#include <math.h>
static inline float dot20(const float *restrict a, const float *restrict b) {
    float x[4]={0,0,0,0};
    for(int j=0;j<20;j+=4)
        for(int u=0;u<4;u++) x[u]+=a[j+u]*b[j+u];
    return (x[0]+x[1])+(x[2]+x[3]);
}
void seek(const float *X, const int32_t *P, const float *Y, const int32_t *Q,
          const int32_t *candidates, int count, int width, int subset,
          float gap, int workers, float *D, int32_t *A, int32_t *B) {
#pragma omp parallel for num_threads(workers) schedule(dynamic,32)
    for (int pair=0;pair<count*width;++pair) {
        int x=pair/width, y=subset?candidates[pair]:pair%width;
        const float *a=X+20*(int64_t)P[x], *b=Y+20*(int64_t)Q[y];
        int n=P[x+1]-P[x],m=Q[y+1]-Q[y];
        float row[n+1];
        int begin[n+1];
        for(int j=0;j<=n;++j) {row[j]=0;begin[j]=j;}
        for (int i=0;i<m;++i) {
            float prev=row[0],left=1e8f;
            int prev_index=begin[0],left_index=0;
            row[0]=left;
            for(int j=1;j<=n;++j) {
                float old=row[j],best=prev;
                int old_index=begin[j],from=prev_index;
                if(old+gap<best) { best=old+gap;from=old_index; }
                if(left+gap<best) { best=left+gap;from=left_index; }
                float local=1.f-dot20(b+i*20,a+(j-1)*20);
                left=best+(local>0?local:0);
                row[j]=left;
                left_index=from;
                begin[j]=from;
                prev=old;
                prev_index=old_index;
            }
        }
        int win=1;
        for(int j=2;j<=n;++j) if(row[j]<row[win])win=j;
        D[pair]=row[win]/m;
        A[pair]=begin[win];
        B[pair]=win;
    }
}
