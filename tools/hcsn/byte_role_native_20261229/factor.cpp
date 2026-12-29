// Two-process CPU replay. Integer state, gate, weight and dense kernels are HIA calls.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <fstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using U=uint64_t;
using W=__uint128_t;
using B=uint8_t;
constexpr U Q=1ULL<<27,R=1ULL<<52;
using F2=U(*)(U,U);
using F3=U(*)(U,U,U);
using F4=U(*)(U,U,U,U);
using Emit=uint32_t(*)(const void*,U,void*,U);
using Read=uint32_t(*)(const void*,U,const void*,U,void*,U,U);
using Oct=std::array<U,8>;
using Quad=std::array<Oct,4>;
using Gate=std::array<U,7>;
using CDF=std::array<Oct,257>;
using Dense=std::array<U,257>;
using Float=std::array<double,17>;
using Scores=std::array<double,23>;
using Header=std::array<U,20>;
struct Counts{
  std::array<uint16_t,256> y{};
  U total=0,kinds=0,cont=0,cont_kinds=0;
  bool add(B x) {
    const bool known=y[x]++!=0;
    ++total; kinds+=!known;
    if(x>=128&&x<192){++cont;cont_kinds+=!known;}
    return known;
  }
};
void need(bool x,const char* why){if(!x)throw std::runtime_error(why);}
U nearest(W n,U d){need(d!=0,"denominator");return U((n+d/2)/d);}
void* openlib(const std::string& dir,const char* name) {
  auto file=dir+"/"+name+".so";
  void* h=dlopen(file.c_str(),RTLD_NOW|RTLD_LOCAL);
  need(h!=nullptr,"HIA library");
  return h;
}
template<typename Fn> Fn bindfn(void* handle,const char* name){
  auto fn=reinterpret_cast<Fn>(dlsym(handle,name));need(fn!=nullptr,"HIA symbol");return fn;
}
struct Runtime {
  F2 pair,strength;
  F3 background;
  F4 combine,update;
  Emit emit;
  Read read;
  std::array<uint32_t,384> maturity{};
  Header stats{};
  W sum=0;
  explicit Runtime(const std::string& dir) {
    auto pulse=openlib(dir,"pulse"),role=openlib(dir,"role"),mass=openlib(dir,"mass");
    pair=bindfn<F2>(pulse,"pulse");
    strength=bindfn<F2>(pulse,"strength");
    combine=bindfn<F4>(pulse,"combine");
    background=bindfn<F3>(role,"background");
    update=bindfn<F4>(role,"update");
    emit=bindfn<Emit>(mass,"materialize");
    read=bindfn<Read>(mass,"read_mass");
    stats[5]=R;stats[6]=1024*R;stats[12]=R;
    need(std::fread(maturity.data(),4,384,stdin)==384,"rates");
    for(U i=0;i<384;i++){
      const W x=W(4)*(i+1)*Q*Q;
      const W a=W(2)*maturity[i];
      need(a>0&&(a-1)*(a-1)*1536<=x&&(a+1)*(a+1)*1536>x,"Q27 rate");
    }
  }
};
struct Cell {
  Runtime& m;
  explicit Cell(Runtime& rt):m(rt){}
  U t=0,hist=0,new_state=0,prior_state=0,raw_hits=0,one_hit=0;
  int tail=0,pending=-1,tag=2;
  double old_fast=0,old_slow=0,extra=0,inhibit=0,pulse=0;
  std::unordered_map<U,Counts> counts;
  std::array<Counts*,7> rows{};
  std::array<Float,7> coeff{};
  Float normal{};
  std::array<Dense,4> outputs{};
  U key(U k) const {
    const U marker=U(1)<<(8*k);
    return marker|(hist&(marker-1));
  }
  void consume(B x){
    need(t<384,"input extent");
    U h=0;
    const U cont=x>=128&&x<192;
    for(U k=0;k<=std::min<U>(t,6);k++) {
      if(counts[key(k)].add(x)&&k)++h;
      ++m.stats[10];
    }
    hist=(hist<<8)|x;
    ++t;++m.stats[0];
    const U span=std::min<U>(64,t);
    const U old=new_state%(2*Q);
    new_state=m.update(old,h,cont,span);
    const U z=cont?Q/2*((h>=5)+(h>=6)):nearest(h*Q,6);
    const U slow=nearest((span-1)*old+(h?Q/2:0),span);
    need(new_state==z*(2*Q)+slow,"new HIA pulse");
    const U hit=nearest(h*Q,6);
    const U a=nearest(prior_state/(2*Q)+hit,2), b=nearest(31*(prior_state%(2*Q))+hit,32);
    prior_state=m.pair(prior_state,h);
    need(prior_state==a*(2*Q)+b,"old HIA pulse");
    raw_hits+=h;one_hit+=h>0;
    pulse=cont?((h>=5)+(h>=6))*.5:h/6.;
    old_fast=(old_fast+h/6.)/2;
    old_slow=(31*old_slow+h/6.)/32;
    extra=(extra+3*pulse)/4;
    inhibit=((span-1)*inhibit+.5*(h>0))/span;
    if(cont) {
      if(++tail>=6)pending=-1;
      else if(pending>0)--pending;
    } else {
      tail=0;
      pending=(x>=194&&x<=244)+(x>=224&&x<=244)+(x>=240&&x<=244);
    }
    tag=pending<0?2:int(pending>0);
  }
  U strength(U state) {
    const U u=m.maturity[t-1];
    U value=m.strength(state,u);
    const U f=state/(2*Q),s=state%(2*Q);
    need(value==nearest(W(u)*(4*Q+3*f-3*s),4*Q)&&value<=7*Q/8,"strength");
    return value;
  }
  U mix(U parent,U n,U d,U r) {
    const U a=parent?nearest((parent-n)*r,parent):3*Q/4;
    const U got=m.combine(parent,n,d,r);
    need(got==nearest(W(n)*a*Q,n*a+d*Q)&&got<Q,"gate");
    return got;
  }
  Quad issue() {
    ++m.stats[1];
    m.stats[4]+=new_state%(2*Q)>0;
    const U rp=strength(prior_state),rn=strength(new_state);
    const double u=std::sqrt(t/1536.);
    auto rate=[u](double x){return u*(1+.75*x);};
    const double mean=rate(old_fast-raw_hits/(6.*t)),pair=rate(old_fast-old_slow);
    const std::array<double,14> rates={mean,pair,.25,.5,u,2*u,mean,pair,rate(pulse-.25),
      rate(extra-.25),rate(pulse-.5*one_hit/t),rate(.25-inhibit),rate(pulse-inhibit),rate(extra-inhibit)};
    std::array<Gate,4> gates{};
    normal.fill(.25);rows.fill(nullptr);
    U parent=0;
    for(U k=0;k<=std::min<U>(t,6);k++){
      auto it=counts.find(key(k));if(it==counts.end())break;
      rows[k]=&it->second;
      auto& row=*rows[k];
      const U n=row.total,d=row.kinds;
      need(n&&d&&d<=n&&(!k||parent>=n),"nested support");
      ++m.stats[2];
      m.stats[11]+=parent==n;
      U old_word,new_word;
      Float& a=coeff[k];a[0]=n/double(n+d);
      if(!k){
        const U kinds=std::max<U>(1,tag==2?d:(tag?row.cont_kinds:d-row.cont_kinds));
        const U scale=tag==1?1:6;
        old_word=mix(0,n,d,rp);
        new_word=m.background(n,kinds,tag==1);
        need(new_word==nearest(W(n)*scale*Q,n*scale+8*kinds),"background");
        gates[0][6]=gates[2][6]=old_word;
        gates[1][6]=gates[3][6]=new_word;
        const double prev=(3.*n)/(3*n+4*d),current=(scale*n)/double(scale*n+8*kinds);
        for(U j=0;j<14;j++)a[j+1]=j<2?prev:current;
        a[16]=prev;
      }else{
        old_word=mix(parent,n,d,rp);
        new_word=mix(parent,n,d,rn);
        gates[0][6-k]=gates[1][6-k]=old_word;
        gates[2][6-k]=gates[3][6-k]=new_word;
        const double size=n*(1.-n/double(parent));
        for(U j=0;j<14;j++)a[j+1]=size*rates[j]/(size*rates[j]+d);
        a[16]=a[13];
      }
      a[15]=new_word/double(Q);
      for(U j=0;j<17;j++)normal[j]+=a[j]*(row.cont/double(n)-normal[j]);
      parent=n;
    }
    Quad weights{};
    for(U j=0;j<4;j++){
      auto& w=weights[j];
      need(m.emit(gates[j].data(),56,w.data(),64)==0,"materialize");
      U rest=R;
      for(U k=0;k<7;k++) {
        const U x=nearest(W(rest)*gates[j][k],Q);
        need(w[k]==x,"mass rounding");
        rest-=x;
        if(j==3)m.stats[3]+=x!=0;
      }
      need(w[7]==rest&&rest>=7499,"mass residual");
      m.stats[12]=std::min(m.stats[12],rest);
    }
    m.stats[5]=std::min(m.stats[5],weights[3][7]);
    return weights;
  }
  void dense(const Quad& w) {
    CDF table;
    table[0].fill(1);table[0][7]=256;
    for(U j=0;j<7;j++)if(rows[j])table[0][6-j]=rows[j]->total;
    Oct prefix{};
    for(U i=0;i<256;i++){
      for(U j=0;j<7;j++)if(rows[j])prefix[6-j]+=rows[j]->y[i];
      ++prefix[7];table[i+1]=prefix;
    }
    for(U a=0;a<4;a++){
      Dense& out=outputs[a];
      need(m.read(w[a].data(),64,table.data(),sizeof(table),out.data(),sizeof(out),tag)==0,"dense HIA");
      Dense reference{};
      for(U j=0;j<8;j++)if(w[a][j]){
        U prev=0,last=0;
        const U n=table[0][j];
        for(U i=0;i<256;i++){
          U v=j==7?1:rows[6-j]->y[i];
          if(!v)continue;
          prev+=v;
          const U next=nearest(W(prev)*w[a][j],n);
          reference[i]+=next-last;last=next;
        }
        need(prev==n&&last==w[a][j],"row sum");
      }
      U sum=0;
      for(U i=0;i<256;i++){
        const U factor=tag==2||tag==int(i>=128&&i<192)?1024:1;
        const U assigned=reference[i]*factor;
        need(assigned>0&&out[i]==assigned,"dense coordinate");
        sum+=assigned;
        m.stats[6]=std::min(m.stats[6],assigned);
        m.stats[7]=std::max(m.stats[7],assigned);
      }
      need(out[256]==sum&&sum<=1024*R&&sum>=R,"normalization");
      m.stats[8]+=256;
    }
    for(U j=0;j<8;j++)m.sum+=(j+1)*W(w[3][j]);
    m.sum+=new_state/(2*Q)+new_state%(2*Q)+outputs[3][256];
    ++m.stats[9];
  }
  Scores score(B y) const {
    Float p;p.fill(1./256);
    for(U k=0;k<7&&rows[k];k++){
      const auto& row=*rows[k];
      const double fraction=row.y[y]/double(row.total);
      for(U j=0;j<17;j++)p[j]+=coeff[k][j]*(fraction-p[j]);
    }
    const double penalty=tag==2||tag==int(y>=128&&y<192)?1.:1./1024;
    Scores scores{};
    scores[0]=1./256;scores[1]=p[0];
    for(U j=0;j<17;j++){
      const double match=tag==2?1.:(tag?normal[j]:1-normal[j]);
      scores[j==16?19:2+j]=p[j]*penalty/(match+(1-match)/1024);
    }
    for(U j=0;j<4;j++){
      const auto& values=outputs[j];
      scores[j==3?18:20+j]=values[y]/double(values[256]);
    }
    for(double& v:scores){
      need(v>0&&v<=1.0000000000002,"probability");
      v=-std::log(std::min(1.,v));
    }
    return scores;
  }
};
static_assert(sizeof(Quad)==256&&sizeof(Header)==160&&sizeof(Scores)==184);
int main(int argc,char** argv) try {
  need(argc==3||argc==4,"arguments");
  const bool replay=argc==4;
  need(std::string(argv[1])==(replay?"read":"write"),"mode");
  Runtime runtime(argv[2]);
  std::array<std::array<B,385>,16> samples;
  need(std::fread(samples.data(),1,sizeof(samples),stdin)==sizeof(samples)&&std::getc(stdin)==EOF,"windows");
  std::ifstream file;
  if(replay){file.open(argv[3],std::ios::binary);need(file.good(),"open weights");}
  std::vector<Scores> losses;
  auto run=[&](const B* body,U n,const B* prefix=nullptr){
    Cell model(runtime);
    if(prefix)for(U i=0;i<64;i++)model.consume(prefix[i]);
    for(U i=0;i<n;i++){
      model.consume(body[i]);
      const Quad w=model.issue();
      if(replay){
        Quad input{};
        file.read(reinterpret_cast<char*>(input.data()),sizeof(input));
        need(file.gcount()==sizeof(input)&&input==w,"weight readback");
        model.dense(input);
        losses.push_back(model.score(body[i+1]));
      }else need(std::fwrite(&w,sizeof(w),1,stdout)==1,"write weights");
    }
  };
  for(auto& b:samples){run(b.data(),256);run(b.data()+256,128);}
  for(U j=0;j<16;j++){
    auto p=samples[j].data();
    run(p+64,320,p);run(p+64,320,samples[(j+15)%16].data());run(p+64,320);
  }
  need(runtime.stats[0]==23552&&runtime.stats[1]==21504,"traffic");
  if(replay){
    need(file.peek()==EOF&&losses.size()==21504,"complete");
    runtime.stats[13]=U(runtime.sum);
    runtime.stats[14]=U(runtime.sum>>64);
    need(std::fwrite(runtime.stats.data(),sizeof(Header),1,stdout)==1,"header");
    need(std::fwrite(losses.data(),sizeof(Scores),losses.size(),stdout)==losses.size(),"losses");
  }
  return 0;
} catch(const std::exception& e) {
 std::fprintf(stderr,"%s\n",e.what());
 return 1;
}
