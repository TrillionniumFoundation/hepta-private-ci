// Optional synthetic native boundary check, independent of Python.
#include "engine.cpp"
#include <cassert>

int main() {
    constexpr int samples=97;
    Vec x(samples*4*F,0.), y(samples,-1.), w(P+D+1), grad(P+D), stats(17), menu(M*U,0.);
    for(int i=0;i<samples;++i) {
        y[i]=2*(i%2)-1.;
        for(int j=0;j<4*F;++j) x[i*4*F+j]=j<2*F ? (i*j+3)%2 : ((i+j)%8)*.125;
    }
    for(int i=1;i<M;++i) menu[i*U+(i%U)]=(i%2?1.:-1.);
    for(int mode=0;mode<2;++mode) {
        auto *e=static_cast<Engine*>(make_engine());
        assert(e!=nullptr);
        assert(add_rows(e,x.data(),int(x.size())-1,y.data(),samples)==-1);
        assert(add_rows(e,x.data(),int(x.size()),y.data(),samples)==0);
        assert(initialize(e,mode,w.data(),D)==-1);
        assert(initialize(e,mode,w.data(),D+1)==0);
        if(mode) {
            assert(scan(e,menu.data(),M*U,-1.,w.data(),P+D)==-1);
            for(int i=0;i<5;++i) assert(scan(e,menu.data(),M*U,-1.,w.data(),P+D+1)==0);
            assert(scan(e,menu.data(),M*U,-1.,w.data(),P+D+1)==-1);
        } else {
            Vec par(P+D,0.);
            assert(gradient(e,par.data(),P,grad.data(),P,w.data(),D+1)==0);
            assert(gradient(e,par.data(),P+D,grad.data(),P+D,w.data(),D+1)==0);
        }
        assert(counters(e,stats.data(),int(stats.size()))==0);
        free_engine(e);
    }
    return 0;
}
