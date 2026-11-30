// Native CPU realization of the existing four-grid wall-only COCO population.
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

template<class T> T sigmoid(T x) { return T(1)/(T(1)+std::exp(-x)); }
template<class T> T positive_gain(T x) { return std::max(x,T(0))+std::log1p(std::exp(-std::abs(x))); }

template<class T> struct Step {
    T drive,next_wall,center,denom,e,p,mu;
    T trans[4][5],der[4][5],quote[4][2];
    Step(T input,const T* state,T eq_gain,T put_gain,const T* grid,
         const T* kernel,const T* quotes,bool want_derivative) {
        const T f=state[4],wall=state[5];
        drive=std::tanh(input+T(.25)*f);
        next_wall=std::log1p(T(.2935240822179327)*drive);
        T mass=0, weighted=0;
        for(int i=0;i<4;++i){mass+=state[i];weighted+=state[i]*grid[i];}
        denom=std::max(mass,T(1e-9));center=weighted/denom;
        e=std::tanh(state[6]/T(20));p=std::tanh(state[7]/T(20));
        mu=T(.08-.02-.23*.23/2)-T(.7)*drive+eq_gain*e*(T(.30)-center)-put_gain*p+(wall-next_wall)/T(.25);
        const T v=std::clamp(mu,T(-4),T(4));
        int k=std::clamp(int(std::floor((v+T(4))*T(128))),0,1023);
        const T u=v-(T(-4)+T(k)/T(128));
        for(int i=0;i<4;++i){
            T total=0,gradient=0;
            for(int j=0;j<5;++j){
                const T *z=kernel+80*k+5*i+j;
                const T raw=((z[0]*u+z[20])*u+z[40])*u+z[60];
                trans[i][j]=std::max(T(0),raw);
                total+=trans[i][j];
                if(want_derivative){
                    der[i][j]=(raw>=0 && mu>=-4 && mu<=4)
                        ? ((T(3)*z[0]*u+T(2)*z[20])*u+z[40]) : 0;
                    gradient+=der[i][j];
                }
            }
            for(int j=0;j<5;++j){
                trans[i][j]/=total;
                if(want_derivative)der[i][j]=(der[i][j]-trans[i][j]*gradient)/total;
            }
            for(int j=0;j<2;++j)quote[i][j]=quotes[2*i+j]+((drive+1)/2)*(quotes[8+2*i+j]-quotes[2*i+j]);
        }
    }
};

template<class T> void forward(int n,int t,int d,const T* x,const unsigned char* mask,
    const T* w,const T* a,const T* b,const T* grid,const T* reset,const T* kernel,
    const T* quotes,T* tape,T* inputs,T* out) {
    std::vector<T> eg(d),pg(d);
    for(int j=0;j<d;++j){eg[j]=positive_gain(a[j]);pg[j]=positive_gain(b[j]);}
    T e0=0,p0=0;
    for(int j=0;j<4;++j){e0+=reset[j]*(quotes[2*j]+quotes[8+2*j])/2;p0+=reset[j]*(quotes[2*j+1]+quotes[9+2*j])/2;}
    for(int i=0;i<n;++i){
        T* s=tape+size_t(i)*(t+1)*d*8;
        for(int j=0;j<d;++j){std::copy(reset,reset+4,s+8*j); s[8*j+4]=s[8*j+5]=0;s[8*j+6]=e0;s[8*j+7]=p0;}
        for(int k=0;k<t;++k,s+=d*8){
            const size_t row=size_t(i)*t+k;
            T* next=s+d*8;
            if(!mask[row]){
                std::copy(s,s+d*8,next);
                for(int j=0;j<d;++j)out[row*d+j]=s[8*j+5];
                continue;
            }
            for(int j=0;j<d;++j){
                T rec=0;
                for(int l=0;l<d;++l)rec+=w[j*d+l]*s[8*l+5];
                inputs[row*d+j]=x[row*d+j]+rec;
                const T* prev=s+8*j;T* dest=next+8*j;
                Step<T> v(inputs[row*d+j],prev,eg[j],pg[j],grid,kernel,quotes,false);
                T flow[5]={};
                for(int h=0;h<4;++h)for(int l=0;l<5;++l)flow[l]+=prev[h]*v.trans[h][l];
                dest[4]=flow[0];dest[5]=out[row*d+j]=v.next_wall;dest[6]=dest[7]=0;
                for(int h=0;h<4;++h){
                    dest[h]=flow[1+h]+prev[4]*reset[h];
                    dest[6]+=dest[h]*v.quote[h][0];dest[7]+=dest[h]*v.quote[h][1];
                }
            }
        }
    }
}
template<class T> void backward(int n,int t,int d,const T* bar,const unsigned char* mask,
    const T* w,const T* a,const T* b,const T* grid,const T* reset,const T* kernel,const T* quotes,
    const T* tape,const T* inputs,T* gx,T* gw,T* ga,T* gb) {
    std::vector<T> eg(d),pg(d),siga(d),sigb(d),adj(8*d),prevbar(8*d),pre(d);
    for(int j=0;j<d;++j){eg[j]=positive_gain(a[j]);pg[j]=positive_gain(b[j]);siga[j]=sigmoid(a[j]);sigb[j]=sigmoid(b[j]);}
    std::fill(gw,gw+d*d,T(0));std::fill(ga,ga+d,T(0));std::fill(gb,gb+d,T(0));
    for(int i=0;i<n;++i){
        std::fill(adj.begin(),adj.end(),T(0));
        for(int k=t-1;k>=0;--k){
            const size_t row=size_t(i)*t+k;
            const T* step=tape+(size_t(i)*(t+1)+k)*d*8;
            if(!mask[row]){
                for(int j=0;j<d;++j){adj[8*j+5]+=bar[row*d+j];gx[row*d+j]=0;}
                continue;
            }
            std::fill(prevbar.begin(),prevbar.end(),T(0));
            for(int j=0;j<d;++j){
                const T* s=step+8*j;
                const T* dest=s+8*d;
                const T* g=adj.data()+8*j;
                T* last=prevbar.data()+8*j;
                Step<T> v(inputs[row*d+j],s,eg[j],pg[j],grid,kernel,quotes,true);
                T gf[5]={g[4],0,0,0,0},gd=0,gm=0;
                for(int h=0;h<4;++h){
                    gf[h+1]=g[h]+g[6]*v.quote[h][0]+g[7]*v.quote[h][1];
                    gd+=dest[h]*((quotes[8+2*h]-quotes[2*h])*g[6]+(quotes[9+2*h]-quotes[1+2*h])*g[7])/2;
                    last[4]+=reset[h]*gf[h+1];
                }
                for(int h=0;h<4;++h)for(int l=0;l<5;++l){
                    last[h]+=gf[l]*v.trans[h][l];gm+=s[h]*gf[l]*v.der[h][l];
                }
                const T centerbar=-gm*eg[j]*v.e;
                const T mass=s[0]+s[1]+s[2]+s[3];
                for(int h=0;h<4;++h)last[h]+=centerbar*(grid[h]-(mass>=T(1e-9)?v.center:T(0)))/v.denom;
                ga[j]+=gm*v.e*(T(.30)-v.center)*siga[j];gb[j]-=gm*v.p*sigb[j];
                last[6]+=gm*eg[j]*(T(.30)-v.center)*(1-v.e*v.e)/20;
                last[7]-=gm*pg[j]*(1-v.p*v.p)/20;
                last[5]+=gm/T(.25);
                T gwall=bar[row*d+j]+g[5]-gm/T(.25);
                gd+=gwall*T(.2935240822179327)/(1+T(.2935240822179327)*v.drive)-gm*T(.7);
                pre[j]=gd*(1-v.drive*v.drive);gx[row*d+j]=pre[j];last[4]+=T(.25)*pre[j];
            }
            for(int j=0;j<d;++j)for(int l=0;l<d;++l){
                gw[j*d+l]+=pre[j]*step[8*l+5];
                prevbar[8*l+5]+=pre[j]*w[j*d+l];
            }
            adj.swap(prevbar);
        }
    }
}
#define WRAP(T,SUFFIX) \
extern "C" void wall_fwd_##SUFFIX(int n,int t,int d,const T*x,const unsigned char*m,const T*w,const T*a,const T*b,const T*g,const T*r,const T*k,const T*q,T*s,T*p,T*o){forward(n,t,d,x,m,w,a,b,g,r,k,q,s,p,o);} \
extern "C" void wall_bwd_##SUFFIX(int n,int t,int d,const T*z,const unsigned char*m,const T*w,const T*a,const T*b,const T*g,const T*r,const T*k,const T*q,const T*s,const T*p,T*x,T*y,T*u,T*v){backward(n,t,d,z,m,w,a,b,g,r,k,q,s,p,x,y,u,v);}
WRAP(float,f)
WRAP(double,d)
