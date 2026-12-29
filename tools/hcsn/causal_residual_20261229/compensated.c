/* Every stored value and primitive operation is binary32. No reassociation.
   The FMA extracts the multiplication residual. TwoSum extracts the residual
   of the weight difference and of each accumulation. */
#include <math.h>
#include <stddef.h>

static inline float residual(float x,float y,float s) {
    float v=s-x;
    return (x-(s-v))+(y-v);
}

void branch(size_t n,size_t d,const float *x,const float *a,
            const float *w,const float *parent,float *out,int enabled) {
    for (size_t i=0;i<n;i++) {
        for (size_t j=0;j<4;j++) {
            float sum=0.f,error=0.f;
            if (!enabled) {
                out[4*i+j]=parent[4*i+j];
                continue;
            }
            for (size_t k=0;k<d;k++) {
                float v=x[i*d+k], v1=a[j*d+k],v2=-w[j*d+k];
                float delta=v1+v2;
                float low=residual(v1,v2,delta);
                float term=v*delta;
                float next=sum+term;
                error+=(residual(sum,term,next)+fmaf(v,delta,-term))+v*low;
                sum=next;
            }
            out[4*i+j]=parent[4*i+j]+(sum+error);
        }
    }
}
