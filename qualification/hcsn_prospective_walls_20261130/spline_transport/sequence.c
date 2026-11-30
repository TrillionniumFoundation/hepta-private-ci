#include <math.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

/* Original banded solver is compiled separately from its pinned upstream blob. */
int hcsn_batch_action(int batch,int atoms,const double *grid,const double *mu,
                      double sigma,double dt,int reverse,const double *input,
                      double *output,double *sensitivity);

static int spline(int n,const double *table,int tables,double lower,double step,
                  double mu,int reverse,const double *src,double *out,double *der) {
    int mid=(int)floor((mu-lower)/step+.5);
    if (mid<1 || mid+1>=tables) return -6;
    double t=(mu-(lower+mid*step))/step;
    double wl=.5*(t-.5)*(t-.5), wc=.75-t*t, wr=.5*(t+.5)*(t+.5);
    double dl=(t-.5)/step, dc=-2*t/step, dr=(t+.5)/step;
    const double *a=table+(size_t)(mid-1)*n*n,*b=a+n*n,*c=b+n*n;
    memset(out,0,n*sizeof(double));
    if(!reverse) memset(der,0,n*sizeof(double));
    for(int i=0;i<n;i++) {
        const double *ar=a+(size_t)i*n,*br=b+(size_t)i*n,*cr=c+(size_t)i*n;
        if(reverse){
            double v=0.;
            for(int j=0;j<n;j++) v+=(wl*ar[j]+wc*br[j]+wr*cr[j])*src[j];
            out[i]=v;
        } else {
            double si=src[i];
            for(int j=0;j<n;j++){
                out[j]+=si*(wl*ar[j]+wc*br[j]+wr*cr[j]);
                der[j]+=si*(dl*ar[j]+dc*br[j]+dr*cr[j]);
            }
        }
    }
    return 0;
}

/* Differentiates the complete sequence loss with respect to every drift and
 * the initial distribution; one-step derivative tape is retained. */
int sequence(int use_cache,int atoms,int steps,const double *grid,double sigma,double dt,
             int reset,const double *table,int tables,double lower,double spacing,
             const double *mu,const double *read,const double *terminal,
             const double *initial,double *state,double *dmu,double *initial_grad,double *objective) {
    const int n=atoms+1;
    double *tape=calloc((size_t)n*steps,sizeof(double));
    double *mem=calloc((size_t)4*n,sizeof(double));
    if(!tape || !mem) {free(tape);free(mem);return -8;}
    double *input=mem,*adj=mem+n,*next_adj=mem+2*n,*scratch=mem+3*n;
    memcpy(state,initial,n*sizeof(double));
    double loss=0.;
    int status=0;
    for(int k=0;k<steps;k++){
        const double *old=state+(size_t)k*n;
        double *new_state=state+(size_t)(k+1)*n,*der=tape+(size_t)k*n;
        if(use_cache) status=spline(n,table,tables,lower,spacing,mu[k],0,old,new_state,der);
        else {
            memcpy(input,old,n*sizeof(double));input[0]=0;
            status=hcsn_batch_action(1,atoms,grid,mu+k,sigma,dt,0,input,new_state,der);
            new_state[reset]+=old[0];
        }
        if(status) goto done;
        loss+=read[k]*new_state[0];
    }
    memcpy(adj,terminal,n*sizeof(double));
    for(int i=0;i<n;i++) loss+=terminal[i]*state[(size_t)steps*n+i];
    for(int k=steps-1;k>=0;k--){
        adj[0]+=read[k];
        double grad=0.;
        for(int i=0;i<n;i++) grad+=tape[(size_t)k*n+i]*adj[i];
        dmu[k]=grad;
        if(use_cache) status=spline(n,table,tables,lower,spacing,mu[k],1,adj,next_adj,scratch);
        else {
            status=hcsn_batch_action(1,atoms,grid,mu+k,sigma,dt,1,adj,next_adj,scratch);
            next_adj[0]=adj[reset];
        }
        if(status) goto done;
        double *tmp=adj;adj=next_adj;next_adj=tmp;
    }
    memcpy(initial_grad,adj,n*sizeof(double));
    *objective=loss;
done:
    free(tape);free(mem);
    return status;
}
