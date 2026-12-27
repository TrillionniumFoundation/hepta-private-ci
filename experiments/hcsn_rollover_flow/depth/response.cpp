// Extra probes use identical input and noise generation as path.cpp.
#define DEPTH_COMPONENT
#include "path.cpp"

double balanced(const Processor& c,const Lane& l,int row,int lo,int hi,int depth,int& max_depth,int& gates){
    if(hi-lo==1){
        max_depth=std::max(max_depth,depth);
        return c.kind==BIT?l.bits[row][lo]:pulse(l.bits[row][lo],l.noise[lo].input);
    }
    int mid=(lo+hi)/2;
    double a=balanced(c,l,row,lo,mid,depth+1,max_depth,gates);
    double b=balanced(c,l,row,mid,hi,depth+1,max_depth,gates);
    gates++;
    if(c.kind==BIT)return int(a)^int(b);
    const Draw& z=l.noise[mid];
    return gate(c.transmit(a,z.front),c.transmit(b,z.local),z,c.kind==HARD);
}

struct State{Pair val,deriv;};
State add(State v,State d,double h){
    return {shift(v.val,d.val,h),shift(v.deriv,d.deriv,h)};
}
double dx(const Coeff& c,double t){return BINS*((3*c.d*t+2*c.c)*t+c.b);}
State field(State s,double a,double b){
    const double x=s.val.x;
    double z=(x+.5)*BINS;
    check(z>=0&&z<BINS,"tangent table");
    int i=int(z);
    const Cubic& c=pol[i];
    double k=eval(c.K,z-i),kx=dx(c.K,z-i),rx=dx(c.R,z-i);
    Pair J=s.deriv;
    return {rhs(s.val,a,b),{(-k-(x-.05)*kx-rx)*J.x+J.y,.03*(rx*J.x-J.y)}};
}
State step(State v,double a,double b,double h){
    State u=field(v,a,b);
    State m=field(add(v,u,h*.5),a,b);
    State n=field(add(v,m,h*.5),a,b);
    State w=field(add(v,n,h),a,b);
    auto combine=[&](Pair p,Pair a,Pair b,Pair c,Pair d){
        return Pair{p.x+h/6*(a.x+2*b.x+2*c.x+d.x),p.y+h/6*(a.y+2*b.y+2*c.y+d.y)};
    };
    return {combine(v.val,u.val,m.val,n.val,w.val),
            combine(v.deriv,u.deriv,m.deriv,n.deriv,w.deriv)};
}

struct Readout{double scalar,slope;Pair value,grad;};
Readout derivative(const Processor& cpu,double j,Channel c){
    check(!cpu.discrete,"derivative cannot include quantizer");
    State v{{.05+j,h0},{1.,0.}};
    Pair z{},grad{};
    double err=0;
    for(int i=0;i<31;i++,c.drift>>=2){
        double a=(c.drift&1)?1.e-5:-1.e-5;
        double b=(c.drift&2)?1.75e-6:-1.75e-6;
        if(cpu.kind==HX){
            for(int l=0;l<cpu.length[i]*cpu.steps;l++)v=step(v,a,b,1./cpu.steps);
        }else{
            err=cpu.exponent[i]*err+(1.-cpu.exponent[i])*(a+b/.175);
        }
        if(i>=29){
            double eta=i==29?c.read0:c.read1;
            double raw=cpu.kind==HX?std::expm1(v.val.x-.05):.04*(j+err-.010)/.045;
            double dr=cpu.kind==HX?(1.+raw)*v.deriv.x:.04/.045;
            double obs=cpu.read(raw,eta);
            if(i==29) {z.x=obs;grad.x=dr*(1.+eta);}
            else {z.y=obs;grad.y=dr*(1.+eta);}
        }
    }
    double t=(z.x*z.x+z.y*z.y)/(2*.017*.017);
    double t4=(t*t)*(t*t);
    double slope=4*t*t*t*(z.x*grad.x+z.y*grad.y)/(.017*.017*(1+t4)*(1+t4));
    return {decode(z.x,z.y),slope,z,grad};
}

void chain_gradient(int trial,const Lane& lane,Model kind,int sub){
    Processor cpu(kind,sub,false);
    for(int r=0;r<ROWS;r++){
        int label=lane.bits[r][0];
        double j=pulse(label,lane.noise[0].input);
        double logsum=0,upper=0,err=0,gate_err=0,above=0,initcheck=0;
        int ntests=0;
        for(int i=1;i<=N;i++){
            const Draw& z=lane.noise[i];
            Readout y=derivative(cpu,j,z.front);
            double a=y.scalar,b=cpu.transmit(pulse(lane.bits[r][i],z.input),z.local);
            if(i==1||(i%128==0)){
                constexpr double h=5.e-7;
                Readout left=derivative(cpu,j-h,z.front),right=derivative(cpu,j+h,z.front);
                Pair u=left.value,v=right.value;
                err=std::max({err,
                    std::abs((v.x-u.x)/(2*h)-y.grad.x)/(1.+std::abs(y.grad.x)),
                    std::abs((v.y-u.y)/(2*h)-y.grad.y)/(1.+std::abs(y.grad.y))});
                double approx=(gate(right.scalar,b,z,false)-gate(left.scalar,b,z,false))/(2*h);
                double t=1./(1.+std::exp(-20*(a+b-2*a*b-.5-z.jitter)));
                double d=.9*t*(1-t)*(1-2*b)*y.slope;
                gate_err=std::max(gate_err,std::abs(approx-d)/(1+std::abs(d)));
                initcheck=std::max(initcheck,std::abs(cpu.transmit(j,z.front)-y.scalar));
                ntests++;
            }
            double t=1./(1.+std::exp(-20*(a+b-2*a*b-.5-z.jitter)));
            double d=std::abs(.9*t*(1.-t)*(1.-2*b)*y.slope);
            check(d>0&&std::isfinite(d),"zero or non-finite derivative");
            logsum+=std::log10(d);
            upper=std::max(upper,d);
            above+=d>1;
            j=gate(a,b,z,false);
            label^=lane.bits[r][i];
            check(bitof(j)==label,"gradient path classification");
        }
        std::cout<<trial<<","<<r<<","<<int(kind)<<","<<sub<<","<<logsum<<","<<upper
                 <<","<<above<<","<<ntests<<","<<err<<","<<gate_err<<","<<initcheck<<"\n"<<std::flush;
    }
}
int main(int argc,char** argv){
    check(argc==5,"table, mode, lanes, substeps");
    load_table(argv[1]);
    std::cout<<std::setprecision(17);
    std::string mode=argv[2];
    int lanes=std::atoi(argv[3]),s=std::atoi(argv[4]);
    for(int i=0;i<lanes;i++){
        if(mode=="tree"){
            Lane l(i,.00024);
            for(Model model:{HX,LEAK,HARD,BIT}){
                Processor cpu(model,s,true);
                long errors=0;
                int depth=0,gates=0;
                for(int r=0;r<ROWS;r++){
                    double out=balanced(cpu,l,r,0,N+1,0,depth,gates);
                    int bit=0;
                    for(int j=0;j<=N;j++)bit^=l.bits[r][j];
                    errors+=bit!=bitof(out);
                }
                check(depth==11&&gates==ROWS*N&&errors==0,"tree");
                std::cout<<i<<","<<int(model)<<","<<depth<<","<<gates<<","<<errors<<"\n";
            }
        }else if(mode=="gradient"){
            Lane l(i,.0005);
            for(Model model:{HX,LEAK})chain_gradient(i,l,model,s);
        }else throw std::runtime_error("unknown mode");
    }
}
