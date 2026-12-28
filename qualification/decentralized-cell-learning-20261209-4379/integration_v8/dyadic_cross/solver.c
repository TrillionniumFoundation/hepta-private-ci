/* Deterministic partial-pivoted binary64 elimination. Verified proposals only. */
#include <float.h>
#include <math.h>
#include <fenv.h>
#ifdef __FAST_MATH__
#error Fast math unsupported
#endif
int solve(int n, int p, const double *a, const double *b, double *x) {
    if(n<1 || p<1 || n>65 || p>10 || FLT_EVAL_METHOD!=0 || fegetround()!=FE_TONEAREST) return 1;
    double r[65][75];
    for(int i=0;i<n;i++){
        for(int j=0;j<n;j++)r[i][j]=a[i*n+j];
        for(int t=0;t<p;t++)r[i][n+t]=b[i*p+t];
    }
    for(int j=0;j<n;j++){
        int piv=j;
        for(int k=j+1;k<n;k++)if(fabs(r[k][j])>fabs(r[piv][j]))piv=k;
        if(!isfinite(r[piv][j]) || r[piv][j]==0.)return 2;
        if(piv!=j)for(int k=j;k<n+p;k++){double u=r[j][k];r[j][k]=r[piv][k];r[piv][k]=u;}
        for(int i=j+1;i<n;i++){
            double u=r[i][j]/r[j][j];
            for(int k=j+1;k<n+p;k++)r[i][k]=r[i][k]-u*r[j][k];
        }
    }
    for(int j=n-1;j>=0;j--)for(int t=0;t<p;t++){
        double v=r[j][n+t];
        for(int k=j+1;k<n;k++)v=v-r[j][k]*x[k*p+t];
        x[j*p+t]=v/r[j][j];
        if(!isfinite(x[j*p+t]))return 3;
    }
    return 0;
}
