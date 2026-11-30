// Extend the preregistered two-state cell with DC input to the slow variable and event supervision.
#include "../allen_voltage/voltage.cpp"

namespace {
struct Driven {
    Cell cell;
    double slow;
    State field(State y,double input) const {
        State k=cell.field(y,input); k.w-=cell.p[1]*slow*input; return k;
    }
    State back(State y,double input, State adj, Params& grad,double& ds) const {
        ds-=adj.w*cell.p[1]*input; grad[1]-=adj.w*slow*input;
        return cell.back_field(y,input,adj,grad);
    }
};

double logistic(double z) {
    if (z>=0) return 1./(1.+std::exp(-z));
    const double e=std::exp(z);return e/(1.+e);
}
}

extern "C" double run_drive(int arm, int sub, int sweeps, const int* limits, const double* input,
    const double* response, const int* spikes, const double* voltage_weight, const double* bin_weight,
    const double* window_weight,int knots,const double* equity,const double* slope,double gamma,
    const double* q,int reverse,double* gradient,double* output,double* uout,double* components) {
    Driven f{Cell{arm,knots-1,gamma,equity,slope,{},{}},q[7]};
    auto& p=f.cell.p;std::copy_n(q,7,p.begin());f.cell.rest=f.cell.quote(p[4]);
    const double dt=p[6]/sub;Params grad{}; double ds=0., lv=0., lc=0., ld=0.;
    const double coeff[5]={1./9,2./9,3./9,2./9,1./9};
    std::vector<Stage> tape;
    for(int j=0;j<sweeps;++j){
        const int first=limits[j], n=limits[j+1]-first;
        if(reverse)tape.resize(n*sub);
        std::vector<double> prob(n+1), flux(n), flux_derivative(n), dflux(n), du(n+1);
        prob[0]=logistic(p[4]/.08);State y{p[4],0};
        for(int t=0;t<n;++t){
            const int i=first+t;
            for(int m=0;m<sub;++m){
                const State k1=f.field(y,input[i]), mid=advance(y,dt/2,k1),k2=f.field(mid,input[i]);
                if(reverse)tape[t*sub+m]={y,mid,k1,k2};
                y=advance(y,dt,k2);
            }
            uout[i]=y.u;output[i]=p[5]*(y.u-p[4]);
            const double v=output[i]-response[i];lv+=voltage_weight[i]*v*v/25.;
            prob[t+1]=logistic(y.u/.08);
            const double d=prob[t+1]-prob[t],root=std::sqrt(d*d+1.e-10);
            flux[t]=(d+root)/2;flux_derivative[t]=(1+d/root)/2;
        }
        for(int t=10;t+40<=n;t+=40){
            double error=0.;for(int k=t;k<t+40;++k)error+=flux[k]-spikes[first+k];
            const double w=window_weight[first+t];lc+=w*error*error;
            if(reverse)for(int k=t;k<t+40;++k)dflux[k]+=2*w*error;
        }
        for(int t=10;t<n;++t){
            double error=0.;
            for(int j=-2;j<=2;++j){const int q=t+j;if(q>=10 && q<n)error+=coeff[j+2]*(flux[q]-spikes[first+q]);}
            const double w=2*bin_weight[first+t];ld+=w*error*error;
            if(reverse)for(int j=-2;j<=2;++j){const int k=t+j;if(k>=10 && k<n)dflux[k]+=2*w*error*coeff[j+2];}
        }
        if(!reverse)continue;
        for(int t=10;t<n;++t){
            const double s=dflux[t]*flux_derivative[t];
            du[t+1]+=s*prob[t+1]*(1-prob[t+1])/.08;
            du[t]-=s*prob[t]*(1-prob[t])/.08;
        }
        State adj{0.,0.};
        for(int t=n-1;t>=0;--t){
            const int i=first+t;const double dv=2*voltage_weight[i]*(output[i]-response[i])/25.;
            grad[5]+=dv*(uout[i]-p[4]);grad[4]-=dv*p[5];adj.u+=du[t+1]+dv*p[5];
            for(int m=sub-1;m>=0;--m){
                const Stage& s=tape[t*sub+m];
                const State mid=f.back(s.midpoint,input[i],{dt*adj.u,dt*adj.w},grad,ds);
                const State initial=f.back(s.start,input[i],{dt*mid.u/2,dt*mid.w/2},grad,ds);
                grad[6]+=(product(adj,s.second)+product(mid,s.first)/2)/sub;
                adj.u+=mid.u+initial.u;adj.w+=mid.w+initial.w;
            }
        }
        grad[4]+=adj.u+du[0];
    }
    std::copy_n(grad.begin(),7,gradient);gradient[7]=ds;
    components[0]=lv;components[1]=lc;components[2]=ld;return lv+lc+ld;
}
