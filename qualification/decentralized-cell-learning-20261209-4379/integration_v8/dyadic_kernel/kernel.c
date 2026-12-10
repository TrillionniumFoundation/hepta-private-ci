/* Fixed-order 24th degree action on three marked rows for the four-bin, two-stage flow.
   Active dimensions 0-5, absorbing dimension 6, two cumulative outputs 7-8. */
#include <math.h>
#include <stddef.h>
#include <float.h>
#include <fenv.h>

static int allowed(const double *a, const double *x) {
    static const unsigned int mask[9] = {
        (1u<<0)|(1u<<1)|(1u<<4)|(1u<<7)|(1u<<8),
        (1u<<0)|(1u<<1)|(1u<<2)|(1u<<8),
        (1u<<1)|(1u<<2)|(1u<<3)|(1u<<8),
        (1u<<2)|(1u<<3)|(1u<<6)|(1u<<8),
        (1u<<4)|(1u<<5),
        (1u<<1)|(1u<<2)|(1u<<5),0,0,0};
    for (size_t row=0;row<9;row++) {
        double sum=0.;
        for(size_t j=0;j<9;j++){
            double z=a[9*row+j];
            if (!isfinite(z) || (z!=0. && !((mask[row]>>j)&1u))) return 0;
            sum+=fabs(z);
        }
        if(sum>2.09999999999998)return 0;
    }
    for (size_t row=0;row<3;row++) {
        double sum=0.;
        for(size_t j=0;j<7;j++){
            double z=x[7*row+j];
            if(!isfinite(z))return 0;
            sum+=fabs(z);
        }
        if(sum>1.09999999999998)return 0;
    }
    return 1;
}

static void row_action(const double *a,const double *x,double *z) {
    double p=x[0],q=x[1],r=x[2],s=x[3],u=x[4],v=x[5];
    for (int k=24;k>=1;k--) {
        const double P=x[0]+(p*a[0]+q*a[9])/k;
        const double Q=x[1]+(((p*a[1]+q*a[10])+r*a[19])+v*a[46])/k;
        const double R=x[2]+(((q*a[11]+r*a[20])+s*a[29])+v*a[47])/k;
        const double S=x[3]+(r*a[21]+s*a[30])/k;
        const double U=x[4]+(p*a[4]+u*a[40])/k;
        const double V=x[5]+(u*a[41]+v*a[50])/k;
        if(k==1) {
            z[6]=x[6]+s*a[33];
            z[7]=p*a[7];
            z[8]=((p*a[8]+q*a[17])+r*a[26])+s*a[35];
        }
        p=P;q=Q;r=R;s=S;u=U;v=V;
    }
    z[0]=p;z[1]=q;z[2]=r;z[3]=s;z[4]=u;z[5]=v;
}

static void basis(const double *a,const double *x,double *z) {
    double matrix[7][9]={{0}};
    for (int i=0;i<6;i++) {
        double unit[7]={0};
        unit[i]=1.;
        row_action(a,unit,matrix[i]);
    }
    matrix[6][6]=1.;
    for (int r=0;r<3;r++)for (int j=0;j<9;j++) {
        double v=x[r*7]*matrix[0][j];
        for (int i=1;i<7;i++) v+=x[r*7+i]*matrix[i][j];
        z[r*9+j]=v;
    }
}

static void dense_action(const double *a,const double *x,double *z) {
    for(int i=0;i<3;i++) {
        double w[9]={0},u[9]={0},v[9];
        for(int j=0;j<7;j++)u[j]=w[j]=x[7*i+j];
        for(int k=24;k>=1;k--) {
            for(int j=0;j<9;j++){
                double t=u[0]*a[j];
                for(int l=1;l<9;l++) t+=u[l]*a[9*l+j];
                v[j]=w[j]+t/k;
            }
            for(int j=0;j<9;j++)u[j]=v[j];
        }
        for(int j=0;j<9;j++)z[9*i+j]=u[j];
    }
}

int apply_transport(size_t n,const double *a,const double *x,double *z,int mode) {
    if(FLT_RADIX!=2 || DBL_MANT_DIG!=53 || fegetround()!=FE_TONEAREST || mode<0 || mode>2)return -1;
    for(size_t i=0;i<n;i++) {
        const double *A=a+81*i,*X=x+21*i;
        double *Z=z+27*i;
        if(!allowed(A,X))return -2;
        if (mode==0)for (int j=0;j<3;j++)row_action(A,X+7*j,Z+9*j);
        else if(mode==1)basis(A,X,Z);
        else dense_action(A,X,Z);
    }
    return 0;
}
