/* Full-step fusion with the unchanged density/age cache contract.
 * The included helpers retain their original branch and pivot predicates.
 * No fast-math, threading, clipping, state reduction or delay ring is used. */
#include "../population_acceleration/kernels.c"
#include <string.h>

enum {
    B_OLD, B_NEW, MOB_OLD, MOB_NEW, FLUX_OLD, EXIT_OLD, DRIVE,
    B_MID, B_VELOCITY, GAP_MID, DIFFUSIVITY, VELOCITY_FACES, PECLET,
    BP, BM, DBP, DBM, RATE_RIGHT, RATE_LEFT, EXIT_RATE, SOURCE,
    SOURCE_B, LOWER, DIAGONAL, UPPER, EMITTED, CACHE_COUNT
};
enum { PARAM_D, PARAM_TAU, PARAM_BASELINE, PARAM_W, PARAM_B };
enum { STATE_ACTIVE, STATE_AGE, STATE_Q };

size_t hcsn_step_cache_count(void) { return CACHE_COUNT; }

static int guarded_boundary(double q, double ell, double upper,
                            double *boundary, double *mobility) {
    double s;
    if (q>=0.) s=1./(1.+exp(-q));
    else { const double e=exp(q); s=e/(1.+e); }
    const double span=upper-ell;
    *boundary=ell+span*s;
    *mobility=span*s*(1.-s);
    if (!isfinite(*boundary) || !(*mobility>0.) ||
        !(*boundary>ell) || !(*boundary<upper)) return 1;
    return 0;
}

int hcsn_population_step(size_t batch, size_t units, size_t cells, size_t ages,
        double dt, double endpoint, double reset, double ell, double guard_upper,
        double width_cells, const double *const *p, const double *const *old,
        const double *forcing, double *const *next, double *const *c) {
    const size_t rows=batch*units, faces=cells-1;
    const double h=1./(double)cells, h2=h*h;
    for (size_t row=0; row<rows; ++row) {
        if (guarded_boundary(old[STATE_Q][row],ell,guard_upper,
                             &c[B_OLD][row],&c[MOB_OLD][row])) return 10;
        const double gap=endpoint-c[B_OLD][row];
        c[EXIT_OLD][row]=2.*p[PARAM_D][row%units]/(gap*gap*h2);
        c[FLUX_OLD][row]=c[EXIT_OLD][row]*old[STATE_ACTIVE][row*cells];
    }
    for (size_t b=0; b<batch; ++b) {
        for (size_t i=0; i<units; ++i) {
            const size_t row=b*units+i;
            double flux_drive=0., boundary_drive=0.;
            for (size_t j=0; j<units; ++j) {
                flux_drive+=c[FLUX_OLD][b*units+j]*p[PARAM_W][i*units+j];
                boundary_drive+=c[B_OLD][b*units+j]*p[PARAM_B][i*units+j];
            }
            c[DRIVE][row]=p[PARAM_BASELINE][i]+flux_drive;
            c[DRIVE][row]+=boundary_drive;
            c[DRIVE][row]+=forcing[row];
            c[DRIVE][row]-=c[B_OLD][row];
            next[STATE_Q][row]=old[STATE_Q][row]+dt*c[DRIVE][row]/p[PARAM_TAU][i];
            if (guarded_boundary(next[STATE_Q][row],ell,guard_upper,
                                 &c[B_NEW][row],&c[MOB_NEW][row])) return 11;
            c[B_MID][row]=(c[B_OLD][row]+c[B_NEW][row])/2.;
            c[B_VELOCITY][row]=(c[B_NEW][row]-c[B_OLD][row])/dt;
            c[GAP_MID][row]=endpoint-c[B_MID][row];
            c[DIFFUSIVITY][row]=p[PARAM_D][i]/(c[GAP_MID][row]*c[GAP_MID][row]);
            c[EXIT_RATE][row]=2.*c[DIFFUSIVITY][row]/h2;
            for (size_t j=0; j<faces; ++j) {
                const size_t k=row*faces+j;
                const double x=(double)(j+1)*h;
                c[VELOCITY_FACES][k]=-(1.-x)*c[B_VELOCITY][row]/c[GAP_MID][row];
                c[PECLET][k]=h*c[VELOCITY_FACES][k]/c[DIFFUSIVITY][row];
                c[BM][k]=-c[PECLET][k];
            }
        }
    }
    int code=hcsn_bernoulli(rows*faces,c[PECLET],c[BP],c[DBP]);
    if (code) return 100+code;
    /* Input/output alias is local to each independent Bernoulli element. */
    code=hcsn_bernoulli(rows*faces,c[BM],c[BM],c[DBM]);
    if (code) return 110+code;
    code=hcsn_reset(rows,cells,endpoint,reset,width_cells,c[B_MID],c[SOURCE],c[SOURCE_B]);
    if (code) return 120+code;
    for (size_t row=0; row<rows; ++row) {
        const size_t base=row*cells, edge=row*faces;
        const double released=old[STATE_AGE][row*ages+ages-1];
        for (size_t j=0; j<faces; ++j) {
            const size_t k=edge+j;
            c[RATE_RIGHT][k]=c[DIFFUSIVITY][row]*c[BM][k]/h2;
            c[RATE_LEFT][k]=c[DIFFUSIVITY][row]*c[BP][k]/h2;
            c[LOWER][k]=-dt*c[RATE_RIGHT][k];
            c[UPPER][k]=-dt*c[RATE_LEFT][k];
        }
        for (size_t j=0; j<cells; ++j) {
            const size_t k=base+j;
            c[DIAGONAL][k]=1.;
            /* Preserve right-then-left-then-exit accumulation order. */
            if (j<faces) c[DIAGONAL][k]+=dt*c[RATE_RIGHT][edge+j];
            if (j>0) c[DIAGONAL][k]+=dt*c[RATE_LEFT][edge+j-1];
            if (j==0) c[DIAGONAL][k]+=dt*c[EXIT_RATE][row];
            next[STATE_ACTIVE][k]=old[STATE_ACTIVE][k]+released*c[SOURCE][k];
        }
    }
    /* Thomas reads each RHS element before writing the same answer element. */
    code=hcsn_thomas(rows,cells,0,c[LOWER],c[DIAGONAL],c[UPPER],
                    next[STATE_ACTIVE],next[STATE_ACTIVE]);
    if (code) return 200+code;
    for (size_t row=0; row<rows; ++row) {
        c[EMITTED][row]=dt*c[EXIT_RATE][row]*next[STATE_ACTIVE][row*cells];
        if (c[EMITTED][row]<0.) return 300;
        for (size_t j=0; j<cells; ++j) {
            const double value=next[STATE_ACTIVE][row*cells+j];
            if (value<0. || !isfinite(value)) return 301;
        }
        next[STATE_AGE][row*ages]=c[EMITTED][row];
        for (size_t j=1; j<ages; ++j)
            next[STATE_AGE][row*ages+j]=old[STATE_AGE][row*ages+j-1];
    }
    return 0;
}

int hcsn_population_vjp(size_t batch, size_t units, size_t cells, size_t ages,
        double dt, double endpoint, const double *const *p,
        const double *const *old, const double *const *next,
        const double *const *c, const double *const *bar_next,
        const double *bar_emitted, double *const *bar_old,
        double *const *bar_p, double *bar_forcing) {
    const size_t rows=batch*units, faces=cells-1;
    const double h=1./(double)cells, h2=h*h;
    double *old_boundary_bar=(double *)malloc(rows*sizeof(double));
    if (!old_boundary_bar) return 400;
    memset(bar_old[STATE_ACTIVE],0,rows*cells*sizeof(double));
    memset(bar_old[STATE_AGE],0,rows*ages*sizeof(double));
    memset(bar_old[STATE_Q],0,rows*sizeof(double));
    memset(bar_p[PARAM_D],0,units*sizeof(double));
    memset(bar_p[PARAM_TAU],0,units*sizeof(double));
    memset(bar_p[PARAM_BASELINE],0,units*sizeof(double));
    memset(bar_p[PARAM_W],0,units*units*sizeof(double));
    memset(bar_p[PARAM_B],0,units*units*sizeof(double));
    for (size_t row=0; row<rows; ++row) {
        const size_t base=row*cells;
        const double ebar=bar_emitted[row]+bar_next[STATE_AGE][row*ages];
        for (size_t j=0; j<cells; ++j)
            bar_old[STATE_ACTIVE][base+j]=bar_next[STATE_ACTIVE][base+j];
        bar_old[STATE_ACTIVE][base]+=dt*c[EXIT_RATE][row]*ebar;
        for (size_t j=0; j+1<ages; ++j)
            bar_old[STATE_AGE][row*ages+j]+=bar_next[STATE_AGE][row*ages+j+1];
    }
    int code=hcsn_thomas(rows,cells,1,c[LOWER],c[DIAGONAL],c[UPPER],
                        bar_old[STATE_ACTIVE],bar_old[STATE_ACTIVE]);
    if (code) { free(old_boundary_bar); return 500+code; }
    for (size_t row=0; row<rows; ++row) {
        const size_t unit=row%units, base=row*cells, edge=row*faces;
        const double *adjoint=bar_old[STATE_ACTIVE]+base;
        const double gap=c[GAP_MID][row], kappa=c[DIFFUSIVITY][row];
        const double released=old[STATE_AGE][row*ages+ages-1];
        const double ebar=bar_emitted[row]+bar_next[STATE_AGE][row*ages];
        double released_bar=0., bmid_bar=0.;
        for (size_t j=0; j<cells; ++j) {
            released_bar+=adjoint[j]*c[SOURCE][base+j];
            bmid_bar+=(released*adjoint[j])*c[SOURCE_B][base+j];
        }
        bar_old[STATE_AGE][row*ages+ages-1]+=released_bar;
        const double exit_bar=dt*next[STATE_ACTIVE][base]*(ebar-adjoint[0]);
        double rate_kappa_bar=0., peclet_kappa_bar=0.;
        double boundary_velocity_bar=0., velocity_bmid_bar=0.;
        for (size_t j=0; j<faces; ++j) {
            const size_t k=edge+j;
            const double right_bar=dt*(adjoint[j+1]-adjoint[j])*next[STATE_ACTIVE][base+j];
            const double left_bar=dt*(adjoint[j]-adjoint[j+1])*next[STATE_ACTIVE][base+j+1];
            rate_kappa_bar+=right_bar*c[BM][k]+left_bar*c[BP][k];
            const double peclet_bar=kappa*(-right_bar*c[DBM][k]+left_bar*c[DBP][k])/h2;
            const double velocity_bar=h*peclet_bar/kappa;
            peclet_kappa_bar+=h*peclet_bar*c[VELOCITY_FACES][k]/(kappa*kappa);
            const double factor=-(1.-(double)(j+1)*h);
            boundary_velocity_bar+=velocity_bar*factor/gap;
            velocity_bmid_bar+=velocity_bar*factor*c[B_VELOCITY][row]/(gap*gap);
        }
        double kappa_bar=(rate_kappa_bar+2.*exit_bar)/h2;
        kappa_bar-=peclet_kappa_bar;
        bmid_bar+=velocity_bmid_bar;
        bar_p[PARAM_D][unit]+=kappa_bar/(gap*gap);
        bmid_bar+=2.*p[PARAM_D][unit]*kappa_bar/(gap*gap*gap);
        old_boundary_bar[row]=.5*bmid_bar-boundary_velocity_bar/dt;
        const double bnew_bar=.5*bmid_bar+boundary_velocity_bar/dt;
        const double coordinate_bar=bar_next[STATE_Q][row]+c[MOB_NEW][row]*bnew_bar;
        bar_old[STATE_Q][row]+=coordinate_bar;
        bar_forcing[row]=dt*coordinate_bar/p[PARAM_TAU][unit];
        bar_p[PARAM_TAU][unit]-=dt*c[DRIVE][row]*coordinate_bar/
                               (p[PARAM_TAU][unit]*p[PARAM_TAU][unit]);
        bar_p[PARAM_BASELINE][unit]+=bar_forcing[row];
    }
    for (size_t b=0; b<batch; ++b) {
        for (size_t i=0; i<units; ++i) {
            for (size_t j=0; j<units; ++j) {
                bar_p[PARAM_W][i*units+j]+=bar_forcing[b*units+i]*c[FLUX_OLD][b*units+j];
                bar_p[PARAM_B][i*units+j]+=bar_forcing[b*units+i]*c[B_OLD][b*units+j];
            }
        }
        for (size_t i=0; i<units; ++i) {
            const size_t row=b*units+i, base=row*cells;
            double flux_bar=0., boundary_bar=0.;
            for (size_t j=0; j<units; ++j) {
                flux_bar+=bar_forcing[b*units+j]*p[PARAM_W][j*units+i];
                boundary_bar+=bar_forcing[b*units+j]*p[PARAM_B][j*units+i];
            }
            old_boundary_bar[row]+=boundary_bar-bar_forcing[row];
            bar_old[STATE_ACTIVE][base]+=c[EXIT_OLD][row]*flux_bar;
            const double coefficient_bar=old[STATE_ACTIVE][base]*flux_bar;
            const double gap=endpoint-c[B_OLD][row];
            bar_p[PARAM_D][i]+=2.*coefficient_bar/(h2*gap*gap);
            old_boundary_bar[row]+=4.*p[PARAM_D][i]*coefficient_bar/(h2*gap*gap*gap);
            bar_old[STATE_Q][row]+=c[MOB_OLD][row]*old_boundary_bar[row];
        }
    }
    free(old_boundary_bar);
    return 0;
}
