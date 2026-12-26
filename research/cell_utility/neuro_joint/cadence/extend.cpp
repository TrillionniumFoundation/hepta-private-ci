// Reuse the validated native equations and expose only a reset and additive readout cache.
#include "../native_edit/engine.cpp"

namespace {
struct Accum {
    int width, rows=0;
    Vec gram, rhs;
    explicit Accum(int d):width(d), gram(d*d), rhs(d) {}
};
}

extern "C" {
int restart_fit(Engine* e) noexcept {
    SAFE(require(e && e->started && e->terminal && e->summed==0);
         e->started=false;
         e->editing=false;
         e->terminal=false;
         e->cursor=0;
         e->count=Count{};
         e->theta.fill(0.);
         e->loss=0.)
}
void* new_readout(int d) noexcept {
    try {
        require(d==D || d==4*F+1 || d==6*F+1);
        return new Accum(d);
    } catch (...) { return nullptr; }
}
void free_readout(Accum* a) noexcept {delete a;}
int update_readout(Accum* a, const double* x, int size, const double* y, int n,
                   double* output,int length) noexcept {
    SAFE(require(a && x && y && output && n>0 && n<=LIMIT-a->rows && size==4*F*n && length==a->width);
         int d=a->width;
         Vec z(n*d);
         for(int r=0;r<n;++r) {
             const double* src=x+4*F*r;
             if(d==D) std::copy_n(src+F,F,z.data()+r*d);
             else std::copy_n(src,4*F,z.data()+r*d);
             if(d==6*F+1) for(int j=0;j<F;++j) {
                 z[r*d+4*F+j]=src[j]*src[3*F+j];
                 z[r*d+5*F+j]=src[j]*src[F+j];
             }
             z[(r+1)*d-1]=1.;
         }
         moments(z.data(),y,n,d,a->gram.data(),a->rhs.data(),a->rows>0);
         Vec factor=a->gram;
         std::copy(a->rhs.begin(),a->rhs.end(),output);
         solve(factor.data(),output,d,false);
         a->rows+=n)
}
}
