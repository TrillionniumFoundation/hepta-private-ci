/* Four conditional first-passages. Two independent copies of one correlated pair. */
#include <math.h>
#include <stddef.h>

static double phi(double x) { return 0.39894228040143267794*exp(-0.5*x*x); }
static double normal(double x) { return 0.5*erfc(-0.70710678118654752440*x); }

/* Plackett integral in correlation from 0 to -1/2 on a 16-node Gauss rule. */
static double cdf_a2(double x, double y) {
    static const double r[]={
        -.0026497662520875154,-.01385624423169185,-.033592199403042061,-.06114889791124925,
        -.095530938899339057,-.13549580558569316,-.17959911230518527,-.22624687254059064,
        -.27375312745940938,-.32040088769481473,-.36450419441430681,-.40446906110066094,
        -.43885110208875078,-.46640780059695797,-.48614375576830815,-.49735023374791248};
    static const double w[]={
        -.0067881148529385441,-.015563380984661864,-.023789627920623151,-.031157242813883518,
        -.037398997204144177,-.042289129848750662,-.04565085376123091,-.04736265261376716,
        -.04736265261376716,-.04565085376123091,-.042289129848750662,-.037398997204144177,
        -.031157242813883518,-.023789627920623151,-.015563380984661864,-.0067881148529385441};
    double p=normal(x)*normal(y);
    for(int i=0;i<16;i++){
        double v=1-r[i]*r[i];
        p+=w[i]*0.15915494309189533577*exp(-.5*(x*x-2*r[i]*x*y+y*y)/v)/sqrt(v);
    }
    return p;
}

static double pair_a2(const double *a,const double *b,double *g) {
    static const int m[6][5]={{1,0,0,1,1},{-1,0,1,1,-1},{1,1,0,-1,-1},
                               {-1,-1,1,0,1},{0,1,-1,-1,1},{0,-1,-1,0,-1}};
    double h0=(b[0]+.5*b[1])/.75,h1=(.5*b[0]+b[1])/.75;
    double sum=0.;
    for(int k=0;k<6;k++){
        int u=m[k][0],v=m[k][1],w=m[k][2],z=m[k][3];
        double ax=u*a[0]+v*a[1],ay=w*a[0]+z*a[1],dx=ax-a[0],dy=ay-a[1];
        double x=ax+b[0],y=ay+b[1],p=cdf_a2(x,y);
        double gx=phi(x)*normal((y+.5*x)*1.1547005383792515);
        double gy=phi(y)*normal((x+.5*y)*1.1547005383792515);
        double scale=m[k][4]*exp(h0*dx+h1*dy);
        sum+=scale*p;
        g[0]+=scale*(u*gx+w*gy+p*((u-1)*h0+w*h1));
        g[1]+=scale*(v*gx+z*gy+p*(v*h0+(z-1)*h1));
        g[2]+=scale*(gx+p*(dx+.5*dy)/.75);
        g[3]+=scale*(gy+p*(.5*dx+dy)/.75);
    }
    return sum;
}

static double pair_independent(const double *a,const double *b,double *g) {
    double value[2],da[2],db[2];
    for(int i=0;i<2;i++){
        double e=exp(-2*a[i]*b[i]),t=normal(b[i]-a[i]);
        value[i]=normal(b[i]+a[i])-e*t;
        da[i]=phi(a[i]+b[i])+e*(2*b[i]*t+phi(b[i]-a[i]));
        db[i]=2*a[i]*e*t;
    }
    g[0]=da[0]*value[1]; g[1]=da[1]*value[0];
    g[2]=db[0]*value[1]; g[3]=db[1]*value[0];
    return value[0]*value[1];
}

int first_hit_four(int n,int correlated,const double *starting,const double *drift,double *q,double *grad) {
    for(int k=0;k<n;k++){
        const double *a=starting+2*k,*b=drift+2*k;
        double *g=grad+4*k;
        for(int j=0;j<4;j++)g[j]=0.;
        if(!(isfinite(a[0])&&isfinite(a[1])&&isfinite(b[0])&&isfinite(b[1])))return 1;
        if(a[0]<=0||a[1]<=0){q[k]=1.;continue;}
        /* Bounds include the graph's complete range, and avoid large image-weight cancellation. */
        if(a[0]>2.0||a[1]>2.0||fabs(b[0])>1.0||fabs(b[1])>1.0)return 2;
        double s=correlated?pair_a2(a,b,g):pair_independent(a,b,g);
        if(!(s>=-2e-12&&s<=1.+2e-12))return 3;
        q[k]=(1-s)*(1+s);
        for(int j=0;j<4;j++)g[j]*=-2*s;
    }
    return 0;
}
