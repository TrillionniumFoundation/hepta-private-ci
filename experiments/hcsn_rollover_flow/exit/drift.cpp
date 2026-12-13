// Outward coefficients for the original cell. Coordinates u=(x-.05)/R,
// v=(h-h*)/(a R). Each interval endpoint is an integer multiple of 1e-15.
#define main() hx_original_decl(); [[maybe_unused]] static void hx_original_main()
#include "../theory/proof.cpp"
#undef main
#include <iostream>

int main(){
    prepare();
    I R=dec(14),scale=root(eps);
    I support=join(b-R,b+R);
    Field local(b,9),band(support,10);
    I rate=2+c*(Eq.eval(support,0)/B)/(1+Eq.eval(support,0)/B);
    check(rate.l>2*unit&&rate.u<3*unit,"reinforced rate");
    std::cout<<"{\"anchor\":"<<show(-local.F[0])<<",\"scale\":"<<show(scale)<<",\"rate\":"<<show(rate)
             <<",\"R\":"<<show(R)<<",\"series\":[";
    for(int n=1;n<=10;n++){
        const Field& jet=n<10?local:band;
        I t=powi(R,n-1);
        if(n>1)std::cout<<",";
        std::cout<<"["<<show(jet.F[n]*t)<<","<<show(jet.G[n]*t/scale)<<"]";
    }
    std::cout<<"]}\n";
}
