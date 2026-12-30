/* Match both sides of a localized name. All costs are nonnegative.
   Coordinates in I and J are [begin,end) for the left and right context. */
#include <stdint.h>
static inline float dot20(const float *a, const float *b) {
    float x[4]={0,0,0,0};
    for(int j=0;j<20;j+=4)
        for(int u=0;u<4;u++) x[u]+=a[j+u]*b[j+u];
    return (x[0]+x[1])+(x[2]+x[3]);
}
static float aligned(const float *a,const float *b,int n,int m,float gap){
    if (n==0||m==0)return .7f*(n+m);
    float row[m+1];
    row[0]=0;
    for(int j=1;j<=m;++j)row[j]=1e8f;
    for(int i=0;i<n;i++){
        float prev=row[0],left=1e8f;
        row[0]=left;
        for(int j=1;j<=m;j++){
            float old=row[j],z=prev;
            if(old+gap<z)z=old+gap;
            if(left+gap<z)z=left+gap;
            float cost=1.f-dot20(a+20*i,b+20*(j-1));
            row[j]=left=z+(cost>0?cost:0.f);
            prev=old;
        }
    }
    return row[m];
}
void compare(const float *X,const int32_t *I,const float *Y,const int32_t *J,
          int n,int m,float gap,int workers,float *D) {
#pragma omp parallel for num_threads(workers) schedule(dynamic,32)
    for(int t=0;t<n*m;t++){
        const int32_t *a=I+4*(t/m),*b=J+4*(t%m);
        float value=0;
        int size=0;
        for(int h=0;h<=2;h+=2){
            int k=a[h+1]-a[h], l=b[h+1]-b[h];
            size+=k+l;
            value+=aligned(X+20*(int64_t)a[h],Y+20*(int64_t)b[h],k,l,gap);
        }
        D[t]=size?2.f*value/size:2.f;
    }
}
