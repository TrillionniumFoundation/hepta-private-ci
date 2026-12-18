/* Stand-alone research kernel. Input matrices are fixed 6x6 binary64 scaled generators.
   Only four active rows, two absorbing rows. Reject outside the supported norm and sparsity. */
#include <math.h>
#include <stddef.h>
#include <float.h>
#include <fenv.h>
static int valid(const double *a) {
    for (int i = 0; i < 6; ++i) {
        double norm = 0;
        for (int j = 0; j < 6; ++j) {
            double z = a[6*i+j];
            if (!isfinite(z)) return 0;
            if (i >= 4 && z != 0) return 0;
            if (z != 0 && !(j == i || (i > 0 && j == i-1) || (i < 3 && j == i+1)
                            || (i == 0 && j == 4) || (i == 3 && j == 5))) return 0;
            norm += fabs(z);
        }
        if (norm > 0.99999999999999) return 0;
    }
    return 1;
}
static void scalar_column(const double *a, double *out, int steps) {
    double p = 0., q = 0., r = 0., s = 0.;
    for (int k=steps; k>0; --k) {
        const double x0 = ((a[0]*p+a[1]*q)+a[4])/k;
        const double x1 = ((a[6]*p+a[7]*q)+a[8]*r)/k;
        const double x2 = ((a[13]*q+a[14]*r)+a[15]*s)/k;
        const double x3 = (a[20]*r+a[21]*s)/k;
        p=x0; q=x1; r=x2; s=x3;
    }
    out[0]=p;out[1]=q;out[2]=r;out[3]=s;
}
static void all_columns(const double *a,double *out,int steps) {
    double v[4][6]={{0}};
    for (int i=0;i<4;++i) v[i][i]=1.;
    for (int k=steps; k>0; --k) {
        for (int j=0;j<6;++j) {
            double p=v[0][j],q=v[1][j],r=v[2][j],s=v[3][j];
            v[0][j]=(j==0)+((a[0]*p+a[1]*q)+(j==4?a[4]:0.))/k;
            v[1][j]=(j==1)+((a[6]*p+a[7]*q)+a[8]*r)/k;
            v[2][j]=(j==2)+((a[13]*q+a[14]*r)+a[15]*s)/k;
            v[3][j]=(j==3)+((a[20]*r+a[21]*s)+(j==5?a[23]:0.))/k;
        }
    }
    for(int i=0;i<4;++i)for(int j=0;j<6;++j)out[6*i+j]=v[i][j];
}
int hepta_shape(size_t count, const double *a, double *out, int steps,int columns) {
    if (FLT_RADIX!=2 || DBL_MANT_DIG!=53 || fegetround()!=FE_TONEAREST || steps<1 || steps>36 ||
        (columns!=1 && columns!=6)) return -1;
    for (size_t z=0; z<count; ++z) {
        if(!valid(a+36*z))return -2;
        if(columns==1)scalar_column(a+36*z,out+4*z,steps);
        else all_columns(a+36*z,out+24*z,steps);
    }
    return 0;
}
