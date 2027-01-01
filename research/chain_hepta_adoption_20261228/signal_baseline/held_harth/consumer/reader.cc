// Portable consumer for the frozen DSADS fold-0 F model. No fit or labels.
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstddef>
#include <cstring>
#include <fstream>
#include <iostream>
#include <numbers>
#include <stdexcept>
#include <string>
#include <vector>

namespace fold {
using complex = std::complex<double>;
using Features = std::array<double,144>;
using Scores = std::array<double,19>;
using Window = std::array<float,1125>;
using Model = std::array<double,2773>;
using Roots = std::array<complex,125>;
static_assert(std::endian::native==std::endian::little && sizeof(double)==8 && sizeof(float)==4);
static_assert(sizeof(Model)==22184 && sizeof(Window)==4500 && sizeof(Scores)==152);

Roots make_roots() {
    Roots table{};
    for (int i=0;i<125;++i) table[i]=std::polar(1.,-2.*std::numbers::pi*i/125.);
    return table;
}
// Decimation in time. The same 125th roots serve all three radix-five stages.
template<std::size_t n>
void transform(const double *x,complex *y,const Roots& r) {
    static_assert(n==1 || n==5 || n==25 || n==125);
    if constexpr (n==1) {
        *y=*x;
    } else {
        constexpr std::size_t m=n/5;
        std::array<complex,n> tmp{};
        for(std::size_t j=0;j<5;++j) transform<m>(x+j*(125/n),tmp.data()+j*m,r);
        for (std::size_t k=0;k<n;++k) {
            auto a=tmp[k%m];
            for(std::size_t j=1;j<5;++j) a+=tmp[k%m+j*m]*r[((j*k)%n)*(125/n)];
            y[k]=a;
        }
    }
}

template<bool fast>
Features describe(const Window& z,const Roots& roots) {
    double centered[9][125]{};
    Features f{};
    for(int c=0;c<9;++c) {
        double u=0,low=z[c],high=z[c],d2=0;
        for(int t=0;t<125;++t) {
            double v=z[t*9+c];
            u+=v; low=std::min(low,v); high=std::max(high,v);
            if(t>0){double d=v-z[(t-1)*9+c];d2+=d*d;}
        }
        u/=125;
        double q=0,lag=0;
        for (int t=0;t<125;++t) {
            double v=z[t*9+c]-u;
            centered[c][t]=v;
            q+=v*v;
            if (t>0) lag+=centered[c][t-1]*v;
        }
        f[c]=u; f[9+c]=std::sqrt(q/125); f[18+c]=low; f[27+c]=high;
        f[36+c]=std::sqrt(d2/124); f[45+c]=lag/124;
        complex spec[125]{};
        if constexpr(fast) transform<125>(centered[c],spec,roots);
        else {
            for(int k=1;k<=62;++k) for(int t=0;t<125;++t)
                spec[k]+=centered[c][t]*roots[(k*t)%125];
        }
        constexpr int offsets[7]={1,2,4,8,16,32,63};
        for(int j=0;j<6;++j) {
            double energy=0;
            for(int k=offsets[j];k<offsets[j+1];++k)energy+=std::norm(spec[k]);
            f[54+9*j+c]=std::sqrt(2*energy)/125;
        }
    }
    int p=108;
    for(int i=0;i<9;++i)for(int j=i+1;j<9;++j) {
        double sum=0;
        for(int t=0;t<125;++t) sum+=centered[i][t]*centered[j][t];
        f[p++]=sum/125;
    }
    return f;
}
template<bool fast>
Scores predict(const Model& m,const Window& x,Window& z,const Roots& roots) {
    for(int t=0;t<1125;++t) {
        int i=t%9;
        z[t]=static_cast<float>(std::clamp((x[t]-m[i])/m[9+i],-5.,5.)/5.);
    }
    auto f=describe<fast>(z,roots);
    Scores y{};
    for(int i=0;i<144;++i)for(int j=0;j<19;++j)y[j]+=f[i]*m[18+i*19+j];
    for(int j=0;j<19;++j) {
        y[j]+=m[2754+j];
        if(!std::isfinite(y[j]))throw std::runtime_error("score");
    }
    return y;
}
}  // namespace fold

int main(int argc,char **argv) try {
    using namespace fold;
    if(argc!=4)throw std::runtime_error("consumer direct|radix model.bin windows.f32");
    std::string which=argv[1];
    if(which!="direct" && which!="radix")throw std::runtime_error("profile");
    std::ifstream file(argv[2],std::ios::binary);
    Model model{};
    if(!file.read(reinterpret_cast<char*>(&model),sizeof model)||file.peek()!=EOF)
        throw std::runtime_error("model size");
    for(double a:model)if(!std::isfinite(a))throw std::runtime_error("coefficient");
    for(int i=9;i<18;++i)if(!(model[i]>0))throw std::runtime_error("scale");
    std::ifstream data(argv[3],std::ios::binary|std::ios::ate);
    auto bytes=data.tellg();
    if(bytes<=0||bytes%sizeof(Window)||bytes>static_cast<std::streamoff>(2280*sizeof(Window)))
        throw std::runtime_error("window length");
    const size_t n=static_cast<size_t>(bytes)/sizeof(Window);
    std::vector<Window> raw(n),norm(n);
    std::vector<Scores> scores(n);
    data.seekg(0);
    if(!data.read(reinterpret_cast<char*>(raw.data()),bytes))throw std::runtime_error("read");
    const auto start=std::chrono::steady_clock::now();
    const auto roots=make_roots();
    auto fn=which=="radix"?predict<true>:predict<false>;
    for(size_t j=0;j<n;++j)scores[j]=fn(model,raw[j],norm[j],roots);
    auto end=std::chrono::steady_clock::now();
    std::cerr<<std::chrono::duration_cast<std::chrono::nanoseconds>(end-start).count()<<'\n';
    std::cout.write(reinterpret_cast<const char*>(scores.data()),n*sizeof(Scores));
    std::cout.write(reinterpret_cast<const char*>(norm.data()),n*sizeof(Window));
    return std::cout?0:2;
} catch(const std::exception& error) {
    std::cerr<<error.what()<<'\n';
    return 1;
}
