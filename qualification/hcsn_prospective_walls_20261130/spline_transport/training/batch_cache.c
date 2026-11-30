/* Reuse the identical scalar C1 stencil from the long-sequence test. */
#include "../sequence.c"

int cache_batch(int batch,int atoms,int count,double lower,double spacing,
                const double *table,const double *mu,int reverse,
                const double *input,double *output,double *derivative) {
    int n=atoms+1;
    for(int i=0;i<batch;i++){
        size_t offset=(size_t)i*n;
        int status=spline(n,table,count,lower,spacing,mu[i],reverse,input+offset,output+offset,derivative+offset);
        if(status)return status;
    }
    return 0;
}
