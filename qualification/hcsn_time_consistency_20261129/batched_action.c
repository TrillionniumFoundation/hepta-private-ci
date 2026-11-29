#include <math.h>
#include <stdlib.h>
#include <string.h>

/* Advection-diffusion in the original, non-midpoint #7284 grid. Each call
 * evolves or transposes one batch. The absorbing node is at index zero. */
static void flux(double z, double *value, double *derivative) {
    if (fabs(z) < .01) {
        double z2=z*z;
        *value = 1-z/2+z2/12-z2*z2/720+z2*z2*z2/30240;
        *derivative = -.5+z/6-z*z2/180+z*z2*z2/5040;
    } else {
        double a=fabs(z), decay=exp(-a), den=-expm1(-a);
        double big = a/den;
        double dbig = 1/den - a*decay/(den*den);
        if (z>0) {
            *value = big*decay;
            *derivative = decay*(dbig-big);
        } else {
            *value = big;
            *derivative = -dbig;
        }
    }
}

static int poisson_weights(double lam, int slices, double *w) {
    /* lam <= 32 by slicing. The next-term geometric bound covers the
     * unaccumulated right tail. Assign this tail to the last power. */
    w[0]=exp(-lam);
    double sum=0.;
    for (int k=0;k<254;++k) {
        double next=w[k]*lam/(k+1);
        if (k+2>lam && next/(1-lam/(k+2))<1e-14/slices) {
            w[k]=fmax(0.,1-sum);
            return k;
        }
        sum+=w[k];
        w[k+1]=next;
    }
    return -1;
}

static void one_slice(int n, int degree, const double *w, const double *lo,
                      const double *diag,const double *hi,const double *dl,
                      const double *dd,const double *dh, int reverse,
                      double *state,double *grad,double *work) {
    double *p=work,*g=p+n,*np=g+n,*ng=np+n;
    memcpy(p,state,(size_t)n*sizeof(double));
    memcpy(g,grad,(size_t)n*sizeof(double));
    for (int i=0;i<n;++i) {state[i]=w[0]*p[i];grad[i]=w[0]*g[i];}
    for (int k=1;k<=degree;++k) {
        for (int i=0;i<n;++i) {
            double y=p[i]*diag[i];
            if (reverse) {
                if(i>0)y+=p[i-1]*lo[i];
                if(i+1<n)y+=p[i+1]*hi[i];
                np[i]=y;
            } else {
                double z=g[i]*diag[i]+p[i]*dd[i];
                if (i>0) {y+=p[i-1]*hi[i-1];z+=g[i-1]*hi[i-1]+p[i-1]*dh[i-1];}
                if (i+1<n) {y+=p[i+1]*lo[i+1];z+=g[i+1]*lo[i+1]+p[i+1]*dl[i+1];}
                np[i]=y;ng[i]=z;grad[i]+=w[k]*z;
            }
            state[i]+=w[k]*y;
        }
        double *swap=p;p=np;np=swap;swap=g;g=ng;ng=swap;
    }
}

int hcsn_batch_action(int batch,int atoms,const double *grid,const double *mu,
                      double sigma,double dt,int reverse,const double *input,
                      double *output,double *sensitivity) {
    const int n=atoms+1;
    if(batch<1||atoms<3||!(dt>0)||!(sigma>0)||!isfinite(dt)||!isfinite(sigma))return -1;
    if(!(grid[0]>0))return -2;
    for(int j=1;j<atoms;++j)if(!(grid[j]>grid[j-1]))return -2;
    double *mem=calloc((size_t)10*n,sizeof(double));
    if(!mem)return -3;
    double *lo=mem,*d=lo+n,*hi=d+n,*dl=hi+n,*dd=dl+n,*dh=dd+n,*work=dh+n;
    double diffusivity=sigma*sigma/2.,weights[256];
    for(int b=0;b<batch;++b) {
        double omega=0.;
        for(int j=0;j<atoms;++j) {
            int i=j+1;
            double west=j?grid[j]-grid[j-1]:grid[0];
            double east=j+1<atoms?grid[j+1]-grid[j]:grid[j]-grid[j-1];
            double width=(j?.5*west:west)+.5*east;
            double v,g;
            flux(mu[b]*west/diffusivity,&v,&g);
            lo[i]=diffusivity*v/(west*width);dl[i]=g/width;
            if(j+1<atoms) {
                flux(-mu[b]*east/diffusivity,&v,&g);
                hi[i]=diffusivity*v/(east*width);dh[i]=-g/width;
            } else {hi[i]=0.;dh[i]=0.;}
            d[i]=-lo[i]-hi[i];dd[i]=-dl[i]-dh[i];
            if(-d[i]>omega)omega=-d[i];
        }
        omega*=1+1e-12;
        const double intensity=omega*dt;
        if(!isfinite(intensity)||!isfinite(mu[b])||!(omega>0.)||intensity>1e6){free(mem);return -4;}
        const int slices=(int)fmax(1.,ceil(intensity/32));
        const int degree=poisson_weights(intensity/slices,slices,weights);
        if(degree<0){free(mem);return -5;}
        for(int i=0;i<n;++i) {
            lo[i]/=omega;hi[i]/=omega;dl[i]/=omega;dh[i]/=omega;dd[i]/=omega;
            d[i]=1+d[i]/omega;
        }
        /* The absorbing entry is reinitialized each batch before it can be
         * used for uniformization; its generator row is identically zero. */
        d[0]=1.;
        double *row=output+(size_t)b*n,*grad=sensitivity+(size_t)b*n;
        memcpy(row,input+(size_t)b*n,(size_t)n*sizeof(double));
        memset(grad,0,(size_t)n*sizeof(double));
        for(int step=0;step<slices;++step)
            one_slice(n,degree,weights,lo,d,hi,dl,dd,dh,reverse,row,grad,work);
    }
    free(mem);
    return 0;
}
