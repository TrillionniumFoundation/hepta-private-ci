// Repriced two-contact cell with kappa=.001. Reuse the interval turn verifier.
#define HX_INCLUDE_ONLY
#include "../hx_noise/noise.cpp"
const I kappa=dec(1), qv=q-r+delta;
const I wv=C/qv, Dv=(p-wv)*exp_small(-qv);
const I Lv=(1-tax)*C+p-wv-Dv, Sv=C+p-wv-Dv;
const I theta=k0(hq,z), denom=s2*(1+hq+a)/2+k0(hq,hq);
const I nv=Lv/(eta-1)+Dv*k0(a+1,z)+wv*theta;
const I cv=Sv/(hq-a-1)+Dv*k0(a+1,hq)+wv*k0(hq,hq);
const I d=1/B-kappa*(nv-theta*cv/denom)/(L/eta+D*k0(a,z)+w*theta-theta*s0);
const I alpha_m=d*s0+kappa*cv/denom;
const I j_m=w*d-alpha_m+kappa*wv;
I gain_m;
Polynomial ae,md,ms;
void setup(){
    check(d.l>0 && alpha_m.l>0&&alpha_m.u<unit,"finite matched boundary");
    check((d*D).mag()<unit && (kappa*Dv).mag()<unit && j_m.mag()<unit,"forcing envelope");
    auto fa=hit(a), fb=hit(a+1), fh=hit(hq);
    Series A{},M{},Z{};
    M[0]=M[1]=alpha_m;
    I fx=1;
    for(int n=0;n<=N;n++){
        Z[n]=alpha_m*fx;
        if(n+2<=N){
            I loss=d*D*fa[n]+kappa*Dv*fb[n]+j_m*fh[n];
            I fe=(delta-kappa*Lv)*fx-(n?I(0):d*L)-loss;
            I fm=(n?I(0):d*S)+kappa*Sv*fx+loss;
            A[n+2]=(2*(r*A[n]-fe)/s2-2*a*(n+1)*A[n+1])/((n+1)*(n+2));
            M[n+2]=(2*(q*M[n]-fm)/s2-2*a*(n+1)*M[n+1])/((n+1)*(n+2));
        }
        fx=fx/(n+1);
    }
    ae.init(A);md.init(M);ms.init(Z);
}
struct Repriced {
    Jet F{},G{},K{},R{},H{},A{},Inf{};
    Repriced(I x,int n){
        check(x.u<=0||x.l>=0,"one-sided jets required");
        I e=kappa*(Sv/qv)*exp_small(x);
        for(int i=0;i<=n;i++){
            I one=i?0:1;
            Inf[i]=e+one*d*S/q;
            I M=x.l>=0?md.eval(x,i):ms.eval(x,i);
            A[i]=x.l>=0?ae.eval(x,i):I(0);
            I load=c*A[i];
            for(int l=1;l<=i;l++){
                M=M-Inf[l]*H[i-l];
                load=load-A[l]*(K[i-l]-(i==l?1:0));
            }
            K[i]=one+load/(1+A[0]);
            H[i]=M/Inf[0];R[i]=one-H[i];
            F[i]=-K[i]*(x-b)-(i?K[i-1]:I(0))-gain_m*R[i];
            G[i]=eps*gain_m*R[i];
            e=e/(i+1);
        }
    }
};
void initialize(){
    prepare();
    setup();
    Field baseline(b,1);
    Repriced target(b,1);
    gain_m=(baseline.F[1]+target.K[0])/(-target.R[1]);
    Repriced at(b,1);
    check(gain_m.l>0&&at.F[1].u<eps.l&&at.K[0].l>0,"stable equilibrium");
    cout<<"{\"kappa\":"<<show(kappa)<<",\"threshold\":"<<show(1/d)
        <<",\"quoted_scale\":"<<show(1/(d+kappa))<<",\"alpha\":"<<show(alpha_m)
        <<",\"gain\":"<<show(gain_m)<<",\"trace\":"<<show(at.F[1]-eps)
        <<",\"risk_slope\":"<<show(at.R[1])<<"}"<<endl;
    ref={at.F[0],at.G[0]/scale};
    for(int i=-cells;i<cells;i++){
        Entry& e=table[i+cells];
        e.center=rational(2*i+1,2*cache_scale);
        Repriced ctr(e.center,ord-1),whole(join(rational(i,cache_scale),rational(i+1,cache_scale)),ord);
        e.full[ord]={whole.F[ord],whole.G[ord]/scale};
        I dx=sym(rational(1,2*cache_scale));
        for(int k=ord-1;k>=0;k--){
            e.c[k]={ctr.F[k]-(k?I(0):ref.f),ctr.G[k]/scale-(k?I(0):ref.k)};
            e.full[k]=e.c[k]+(dx*(k+1))*e.full[k+1];
        }
    }
}
// The only variable readout is the endogenous quote divided by the base load.
// The rest quote is fixed by the contract. No inverse logarithm is necessary.
void transfer(int power,I quote_error,I low_amp,I high_amp,I max_relative){
    I decoded_error=quote_error*(d*exp_small(-b)/kappa + max_relative);
    I lo=low_amp+decoded_error,hi=high_amp-decoded_error;
    auto gate=[&](I u){
        return dec(60)*powi(u,power)/(powi(dec(17),power)+powi(u,power));
    };
    I low_write=gate(I(lo.u,lo.u));
    I high_write=gate(I(hi.l,hi.l));
    check(hi.l>0 && low_write.u<dec(18).l && high_write.l>dec(50).u,"quote relay");
    cout<<"{\"power\":"<<power<<",\"relative_quote_error\":"<<show(quote_error)
        <<",\"decoded_error\":"<<show(decoded_error)
        <<",\"quiet_write_upper\":"<<show(low_write)
        <<",\"firing_write_lower\":"<<show(high_write)<<"}"<<endl;
}
#ifndef HX_REPRICE_LIB
int main(){
    initialize();
    disturbance=rational(10,1000000);
    floor_radius=rational(170,100000);
    I goal=rational(53,10000),v=dec(18),duration=0;
    int n=0;
    while(v.u>goal.l){
        Turn t=circuit(0,v,true);
        t.time=quiet_duration(t.radius);duration=duration+t.time;
        print(++n,"quiet",t);
        check(t.lx.l>0&&t.upper.u<v.l,"low progress");
        v=t.upper;
        check(n<50,"number of turns");
    }
    Turn quiet=circuit(0,I(goal.u,goal.u),true);
    quiet.time=quiet_duration(quiet.radius);
    print(n,"quiet invariant",quiet);
    I amp=rational(55,10000);
    check(quiet.upper.u<goal.l&&(quiet.hx-b-amp).u<0&&(quiet.lx-b+amp).l>0,"quiet invariant");
    Turn initial=circuit(dec(50),dec(60));
    print(0,"fire",initial);
    I left=rational(3955,100000),right=rational(3985,100000);
    check(initial.lower.l>left.u&&initial.upper.u<right.l,"fire entry");
    Turn high=circuit(I(left.l,left.l),I(right.u,right.u),false,true);
    print(1,"fire invariant",high);
    check(high.lower.l>left.u&&high.upper.u<right.l,"fire invariant");
    check(duration.u<959*unit&&initial.time.u<84*unit,"time budget");
    I rms=pairs(high,join(dec(15800),dec(16200)));
    I worst=dec(224),upper=dec(164);
    check((high.lx-b+worst).l>0&&(high.hx-b-upper).u<0&&upper.l>amp.u,"exponent envelope");
    I low_amp=exp_small(amp)-1;
    I high_amp=I(rms.l,rms.l)*(1-exp_small(-worst))/worst;
    cout<<"{\"quiet_time\":"<<show(duration)<<",\"rest_quote\":"<<show((1+kappa*exp_small(b)/d)/(d+kappa))
        <<",\"decoded_quiet_upper\":"<<show(low_amp)
        <<",\"decoded_firing_lower\":"<<show(high_amp)<<"}"<<endl;
    transfer(8,rational(5,10000),low_amp,high_amp,exp_small(upper));
    transfer(12,rational(6,10000),low_amp,high_amp,exp_small(upper));
}
#endif
