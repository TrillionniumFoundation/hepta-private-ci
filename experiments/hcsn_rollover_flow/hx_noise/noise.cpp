// Bounded-drift validation of the original autonomous dual-contact cell.
#define main() hx_original_main_decl(); [[maybe_unused]] static void hx_original_main()
#include "../theory/proof.cpp"
#undef main
using std::cout;
using std::endl;

const I scale=dec(175);
I disturbance,floor_radius;
const int cache_scale=256, cells=85, ord=6;
struct Values{ I f,k; };
Values operator+(const Values& x,const Values& y){return {x.f+y.f,x.k+y.k};}
Values operator*(I k,const Values& x){return {k*x.f,k*x.k};}
Values combine(const Values& x,const Values& y){return {join(x.f,y.f),join(x.k,y.k)};}
struct Entry {
    I center;
    std::array<Values,ord+1> c;
    std::array<Values,ord+1> full;
    Values eval(I x,int d) const{
        if (x.l<=center.l-unit/(2*cache_scale)&&x.u>=center.u+unit/(2*cache_scale))return full[d];
        I dx=x-center;
        Values val=full[ord];
        for(int k=ord-1;k>=d;k--){
            val=c[k]+((dx*(k+1))/(k+1-d))*val;
        }
        return val;
    }
};
Entry table[2*cells];
Values ref;
void precalc(){
    prepare();
    Field anchor(b,0);
    ref={anchor.F[0],anchor.G[0]/scale};
    for(int i=-cells;i<cells;i++){
        Entry& e=table[i+cells];
        e.center=rational(2*i+1,2*cache_scale);
        Field ctr(e.center,ord-1),whole(join(rational(i,cache_scale),rational(i+1,cache_scale)),ord);
        e.full[ord]={whole.F[ord],whole.G[ord]/scale};
        I dx=sym(rational(1,2*cache_scale));
        for(int k=ord-1;k>=0;k--){
            e.c[k]={ctr.F[k]-(k?I(0):ref.f),ctr.G[k]/scale-(k?I(0):ref.k)};
            e.full[k]=e.c[k]+(dx*(k+1))*e.full[k+1];
        }
    }
}
Values val(I x,int k=0){
    Z l=(x.l*cache_scale)>>bits,u=(x.u*cache_scale)>>bits;
    check(l>=-cells&&u<cells,"Taylor cache range");
    long a=l.get_si(),z=u.get_si();
    if(a==z)return table[a+cells].eval(x,k);
    Values v=table[a+cells].eval({x.l,(a+1)*(unit/cache_scale)},k);
    for(long j=a+1;j<z;j++)v=combine(v,table[j+cells].full[k]);
    return combine(v,table[z+cells].eval({z*(unit/cache_scale),x.u},k));
}
struct Ray{
    I a,bx,c,d;
    Ray(int j){
        int x[]={1,1,0,-1,-1,-1,0,1,1};
        int y[]={0,-1,-1,-1,0,1,1,1,0};
        a=x[j];bx=y[j];c=x[j+1]-x[j];d=y[j+1]-y[j];
    }
    I xx(I s)const{return a+c*s;}
    I yy(I s)const{return bx+d*s;}
};
struct Map{
    I x,y,f,k,T,R,Td,Rd;
    Map(Ray ray,I s,I r){
        x=ray.xx(s);y=ray.yy(s);
        Values v=val(b+r*x);
        f=v.f+scale*r*y;
        k=v.k-eps*r*y;
        T=y*f-x*k;
        R=ray.c*k-ray.d*f;
        Td=T+sym((I(0,x.mag())+I(0,y.mag()))*disturbance);
        Rd=R+sym(disturbance);
    }
};

using Poly=std::array<I,6>;
I prod(const Poly& v,const Poly& u,int n){
    I a=0;
    for(int i=0;i<=n;i++)a=a+v[i]*u[n-i];
    return a;
}
// Normalized coefficients c_i of r(s+t)=r(s)+sum c_i t^i.
Poly series(Ray ray,I s,I r,int n){
    Poly u{},T{},R{},Q{},X{},powers[6]{};
    u[0]=r; I x=ray.xx(s),y=ray.yy(s);
    Values v[5];
    for(int k=0;k<n;k++)v[k]=val(b+x*r,k);
    I prevf=0,prevk=0;
    for(int i=0;i<n;i++){
        X[i]=u[i]*x+(i?ray.c*u[i-1]:I(0));
        I Y=u[i]*y+(i?ray.d*u[i-1]:I(0));
        Values A=i?Values{0,0}:v[0];
        if(i)powers[1][i]=X[i];
        for(int j=1;j<=i;j++){
            if(j>1)powers[j][i]=prod(powers[1],powers[j-1],i);
            A=A+powers[j][i]*v[j];
        }
        I f=A.f+scale*Y,k=A.k-eps*Y;
        T[i]=y*f-x*k+ray.d*prevf-ray.c*prevk;
        R[i]=ray.c*k-ray.d*f;
        I top=prod(u,R,i);
        for(int j=1;j<=i;j++)top=top-T[j]*Q[i-j];
        Q[i]=top/T[0];
        u[i+1]=Q[i]/(i+1);
        prevf=f;prevk=k;
    }
    return u;
}

struct Edge{I span,end;};
bool enclose(Ray ray,I s,I dt,I r,int sign,Edge& out){
    I t=join(s,s+dt), clock(0,dt.u);
    Map origin(ray,s,r);
    check(origin.Td.l>0,"angular sign at start");
    I rough=r+clock*r*origin.Rd/origin.Td;
    I W=rough.pad((rough.u-rough.l)/4+unit/1000000000);
    if(W.l<=0 || (b+ray.xx(t)*W).mag()>=unit*33/100)return false;
    for(int it=0;it<7;it++){
        Map m(ray,t,W);
        if(m.Td.l<=0)return false;
        I V=r+clock*W*m.Rd/m.Td;
        if(!V.within(W)){
            W=V.pad((V.u-V.l)/8+unit/1000000000);
            if(W.l<=0 || (b+ray.xx(t)*W).mag()>=unit*33/100)return false;
            continue;
        }
        Values deriv=val(b+W*m.x,1);
        I fr=deriv.f*m.x+scale*m.y, kr=deriv.k*m.x-eps*m.y;
        I L=m.R/m.T+W*(m.f*kr-m.k*fr)/(m.T*m.T);
        I H=dt*I(0,L.mag());
        if(H.u>=unit/16)return false;
        I drift=W*disturbance*I(0,m.f.mag()+m.k.mag())/(m.T*m.Td);
        I noise=dt*drift/(1-H);
        I xb=b+m.x*W;
        int n=xb.l<=0&&xb.u>=0?3:5;
        Poly at=series(ray,s,r,n-1);
        I tail=powi(dt,n)*series(ray,t,W,n)[n];
        if(tail.mag()>noise.u/30 && dt.u>unit/65536)return false;
        I y=at[n-1];
        for(int i=n-2;i>=0;i--)y=at[i]+dt*y;
        I res=y+tail+sym(noise);
        Z v=sign<0?res.l:res.u;
        out={V,I(v,v)};
        return true;
    }
    return false;
}

struct Step{I time,x,dx;int sector;};
struct Turn{
    I lower,upper,time,lx,hx,radius;
    long steps;
    std::vector<Step> windows;
};
I timing(Ray ray,I s,I span,int depth=0){
    Map m(ray,s,span);
    if(m.Td.l>0&&(m.Td.u*4<5*m.Td.l||depth>4))
        return span/m.Td;
    if(depth>=12)throw std::runtime_error("angular speed vanished inside");
    Z mid=span.center().l;
    return join(timing(ray,s,{span.l,mid},depth+1),timing(ray,s,{mid,span.u},depth+1));
}
I sq(I x);
I intersect(I x,I y){return {std::max(x.l,y.l),std::min(x.u,y.u)};}
I quotient_speed(Ray ray,I t,I span){
    I x=ray.xx(t),y=ray.yy(t);
    I u=x*span,mid=u.center();
    Values coeff2=val(b+u,1);
    check(mid.l!=0,"zero center offset");
    Values ratio=(1/mid)*val(b+mid);
    // Mean-value bound over the entire interval.
    Values shift;
    if(u.l>rational(1,1000).u||u.u<-rational(1,1000).u){
        Values direct={val(b+u).f/u,val(b+u).k/u};
        Values deriv={(coeff2.f-direct.f)/u,(coeff2.k-direct.k)/u};
        shift=(u-mid)*deriv;
    }else{
        Values d2=val(b+join(u,0),2);
        shift=(u-mid)*d2;
    }
    Values quot=ratio+shift;
    return scale*sq(y)+(eps+quot.f)*x*y-quot.k*sq(x)
            +sym((I(0,x.mag())+I(0,y.mag()))*disturbance/span);
}
Turn circuit(I lo,I hi,bool low=false,bool save=false,bool broad=false){
    Turn v{lo,hi,0,b,b,0,0,{}};
    for(int j=0;j<8;j++){
        Ray ray(j);
        I s=0;
        while(s.l<unit){
            I dt=rational(1,(low&&!broad)?16:(save?256:64));
            while((s+dt).u>unit)dt=dt/2;
            Edge l,u;
            while(!enclose(ray,s,dt,hi,1,u)||(!low&&!enclose(ray,s,dt,lo,-1,l))){
                dt=dt/2;
                check(dt.l>unit/(1L<<24),"subdivision collapsed");
            }
            I t=join(s,s+dt);
            I span(low?Z(0):l.span.l,u.span.u);
            I x=ray.xx(t)*span;
            if((b+x).l<v.lx.l)v.lx=b+x;
            if((b+x).u>v.hx.u)v.hx=b+x;
            if(low){
                v.radius=join(v.radius,u.span);
                check(u.span.l>floor_radius.u,"outer envelope reaches inner floor");
                if(broad){
                    check(v.lx.l>0,"quiet branch touches boundary");
                    v.time=v.time+dt*timing(ray,t,I(floor_radius.l,span.u));
                }else check(span.u<dec(25).l,"outer envelope too large");
            }else{
                I time=dt*timing(ray,t,span);
                if(save){
                    I speed=quotient_speed(ray,t,span);
                    if(speed.l>0)time=intersect(time,dt/speed);
                }
                v.time=v.time+time;
                if(save){
                    v.windows.push_back({time,x,val(b+x).f+scale*ray.yy(t)*span+sym(disturbance),j});
                    if((b+x).l<=0&&(b+x).u>=0){
                        I f=val(0).f+scale*ray.yy(t)*span+sym(disturbance);
                        check(j<5?f.u<0:f.l>0,"threshold crossing");
                    }
                }
                lo=l.end;
            }
            hi=u.end;
            if(save&&j==4&&(s+dt).l==unit)check(lo.l>b.u,"negative excursion");
            check(lo.u<hi.l,"reversed enclosure");
            s=s+dt;
            v.steps++;
            check(v.steps<100000,"excess steps");
        }
    }
    v.lower=lo;v.upper=hi;
    return v;
}
void print(int trial,const char* zone,const Turn& t){
    cout<<"{\"zone\":\""<<zone<<"\",\"turn\":"<<trial<<",\"lower\":"<<show(t.lower)
        <<",\"upper\":"<<show(t.upper)<<",\"total_time\":"<<show(t.time)
        <<",\"low_x_box\":"<<show(t.lx)<<",\"high_x_box\":"<<show(t.hx)
        <<",\"steps\":"<<t.steps<<"}"<<endl;
}
I sq(I x){
    Z lo=(x.l<0&&x.u>0)?Z(0):std::min(Z(x.l*x.l),Z(x.u*x.u));
    return {lo>>bits,-((-x.mag()*x.mag())>>bits)};
}
I pairs(const Turn& turn,I delay){
    const auto& w=turn.windows;
    int n=w.size(),count=0;
    check(turn.time.l>delay.u,"multiple revolutions");
    I least=1;
    long si=0,fi=0;
    std::vector<I> cum(2*n+1);
    for(int i=0;i<2*n;i++){
        I a=cum[i],dt=w[i%n].time;
        cum[i+1]=I(a.l+dt.l,a.u+dt.u);
        check(dt.l>0,"nonpositive duration");
    }
    int j=0;
    for(int i=0;i<n;i++){
        while(cum[j+1].u<cum[i].u+delay.l)j++;
        int old=count;
        for(int k=j;k<=i+n&&cum[k].l<=cum[i+1].l+delay.u;k++){
            I ms=(sq(w[i].x)+sq(w[k%n].x))/2;
            if(ms.l<least.l){least=ms;si=i;fi=k%n;}
            count++;
        }
        check(count>old,"empty pair range");
    }
    cout<<"{\"pairs\":"<<count<<",\"gap\":"<<show(delay)<<",\"minimum_rms\":"<<show(root(least))
        <<",\"indices\":["<<si<<","<<fi<<"],\"x1\":"<<show(w[si].x)<<",\"x2\":"<<show(w[fi].x)<<"}"<<endl;
    return root(least);
}
// Positive angular speed on every annulus between the floor and the
// current outer radius. Integrate its reciprocal upper bound per sector.

I quiet_duration(I limit){
    check(limit.u<dec(25).l,"quiet envelope radius");
    Values D=val(b,1), D2=val(b+sym(limit),2);
    I duration=0;
    const int grid=32;
    for(int j=0;j<8;j++){
        Ray ray(j);
        for(int i=0;i<grid;i++){
            I t=join(rational(i,grid),rational(i+1,grid));
            I x=ray.xx(t),y=ray.yy(t);
            Values quot=D+(x*I(floor_radius.l,limit.u))*D2;
            I speed=scale*sq(y)+(eps+quot.f)*x*y-quot.k*sq(x)
                  +sym((I(0,x.mag())+I(0,y.mag()))*disturbance/floor_radius);
            check(speed.l>0,"quiet angular speed");
            duration=duration+1/(grid*speed);
        }
    }
    return duration;
}
void verify(bool wide){
    disturbance=rational(wide?10:1,1000000);
    floor_radius=rational(wide?170:15,100000);
    I limit=wide?rational(53,10000):rational(48,100000);
    I target=wide?rational(55,10000):rational(5,10000);
    I d=dec(18),t=0;
    int n=0;
    while(d.u>limit.l){
        check(n<80,"quiet turn limit");
        Turn v=circuit(0,d,true);
        check(v.upper.u<d.l,"quiet progress");
        v.time=quiet_duration(v.radius);
        t=t+v.time;
        print(++n,"quiet",v);
        d=v.upper;
    }
    Turn v=circuit(0,I(limit.u,limit.u),true);
    v.time=quiet_duration(v.radius);
    print(n,"quiet invariant",v);
    check(v.upper.u<limit.l,"quiet invariant");
    check((v.hx-b-target).u<0&&(v.lx-b+target).l>0,"quiet read amplitude");
    Turn h=circuit(dec(50),dec(90));print(0,"high",h);
    I left=rational(wide?40020:40111,1000000);
    I right=rational(wide?40220:40132,1000000);
    check(h.lower.l>left.u&&h.upper.u<right.l,"high entry");
    Turn repeat=circuit(I(left.l,left.l),I(right.u,right.u),false,true);
    check(repeat.lower.l>left.u&&repeat.upper.u<right.l,"high invariant");
    print(1,"high invariant",repeat);
    I lo=wide?dec(16300):dec(17900),hi=wide?dec(16700):dec(18100);
    I rms=pairs(repeat,join(lo,hi));
    check(t.u<(wide?958:1802)*unit&&h.time.u<(wide?83:82)*unit,"readiness");
    check(rms.l>rational(wide?30877:34578,1000000).u,"amplitude");
    auto receive=[&](I M)->I{
        if(wide)return dec(90)*powi(M,8)/(powi(dec(19),8)+powi(M,8));
        return dec(90)*powi(M,2)/(root(rational(4,10000)*rational(5,10000))+powi(M,2));
    };
    I low_write=receive(target+dec(10));
    I high_write=receive(I(rms.l,rms.l)-dec(10));
    check(rms.l>dec(10).u&&low_write.u<dec(18).l&&high_write.l>dec(50).u,"decoder");
    cout<<"{\"profile\":\""<<(wide?"wide":"base")<<"\",\"fast_disturbance\":"<<show(disturbance)
        <<",\"slow_disturbance\":"<<show(disturbance*scale)
        <<",\"quiet_turns\":"<<n<<",\"quiet_budget\":"<<show(t)
        <<",\"low_write_upper\":"<<show(low_write)<<",\"high_write_lower\":"<<show(high_write)<<"}"<<endl;
}
#ifndef HX_INCLUDE_ONLY
int main(){
    precalc();
    verify(false);
    verify(true);
}
#endif
