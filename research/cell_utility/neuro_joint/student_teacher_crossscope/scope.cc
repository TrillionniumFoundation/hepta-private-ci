// Observe only authorized aggregate codes and confirmed rows when predicting.
#include "../student_teacher_crossshards/layout.hpp"

namespace visibility {
enum Kind {DICT, NONEMPTY, UNIQUE_SLOT, SOURCE_COUNT, SLOT_COUNT, COUNTS, SOURCE_SET,
           SLOT_SET, SINGLE=8, OMIT=14, ARMS=20};
constexpr int STOP=2;
static int pop(int v){return __builtin_popcount(unsigned(v));}
static int actors(int mask){
    int flag=0;
    for(int s=0;s<3;++s) if(mask&(3<<(2*s))) flag|=1<<s;
    return flag;
}
static int base(int p,int layer){
    if(p>=OMIT) return (p-OMIT==layer)?NONEMPTY:SLOT_SET;
    if(p>=SINGLE) return (p-SINGLE==layer)?SLOT_SET:NONEMPTY;
    return p;
}
static int symbol(int p,int v){
    int a=pop(actors(v)),b=pop(v);
    switch(p){
        case DICT: case NONEMPTY: return 0;
        case UNIQUE_SLOT: return b==1;
        case SOURCE_COUNT: return a-1;
        case SLOT_COUNT: return b-1;
        case COUNTS: return (a==1?0:a==2?2:5)+b-a;
        case SOURCE_SET: return actors(v);
        case SLOT_SET: return v;
    }
    throw std::runtime_error("unknown visibility");
}
constexpr int width[]={0,0,1,2,3,4,3,6};
struct SymbolTable {
    int tokens[8][64]{};
    SymbolTable(){
        for(int p=0;p<8;++p) for(int v=1;v<64;++v){
            int value=symbol(p,v);
            require(value>=0 && value<(1<<width[p]));
            tokens[p][v]=value;
        }
    }
};
static const SymbolTable lookup;

struct Registration {
    Codes masks{},layers{};
    explicit Registration(const Job& job){
        // Unlabelled only. No raw keys from missing reports enter infer().
        for(int s=0;s<3;++s) for(int i=0;i<8;++i) for(int d=0;d<6;++d){
            int k=job.bundle[s][i].ids[d];
            if(masks[k]) require(layers[k]==d);
            masks[k]|=U(1<<(2*s+i/4));
            layers[k]=U(d);
        }
        for(int k=1;k<=job.width;++k) require(masks[k]!=0);
    }
};

struct Packed {
    std::array<U,108> buffer{};
    int bits=0;
    Packed(int p,const Registration& catalog,int w){
        for(int k=1;k<=w;++k){
            int op=base(p,catalog.layers[k]);
            int value=lookup.tokens[op][catalog.masks[k]];
            for(int j=0;j<width[op];++j,++bits)
                buffer[bits/8]|=U(((value>>j)&1)<<(bits%8));
        }
    }
    int read(int op,int& at) const{
        int value=0;
        for(int j=0;j<width[op];++j,++at){
            require(at<bits);
            value|=((buffer[at/8]>>(at%8))&1)<<j;
        }
        return value;
    }
};

struct Present {
    int live=0,missing=0;
    Codes hits{},veto{};
    void accept(int j,const std::array<Example,4>& bundle){
        live|=1<<j;
        for(int i=0;i<4;++i){
            for(U k:bundle[i].ids){
                hits[k]|=U(1<<j);
                veto[k]|=bundle[i].veto;
            }
        }
    }
};
struct Info {
    Word count=0,unique=0,known=0,unknown=0;
};
struct Decision {
    Codes flags{};
    U predict(const Keys& q) const{
        for(int i=5;i>=0;--i) if(flags[q[i]]) return U(flags[q[i]]-1);
        return 0;
    }
};
static Decision infer(const Present& m,const Codes& layer,int w,int p,
                      const Packed* code,Info& measured,bool allow){
    Decision answer;
    if(!allow){
        answer.flags.fill(1+STOP);
        return answer;
    }
    // A revoked summary is not inspected. The dictionary must still be allowed.
    if(!code) p=DICT;
    int at=0;
    for(int k=1;k<=w;++k){
        int op=base(p,layer[k]);
        int mark=code?code->read(op,at):0;
        U any=0;
        int count=0;
        for(int v=op==DICT?0:1;v<64;++v){
            if((v&m.live)==m.hits[k] && lookup.tokens[op][v]==mark){
                any|=U(v);
                ++count;
            }
        }
        require(count>0);
        ++measured.count;
        measured.unique+=count==1;
        measured.known+=m.hits[k]!=0;
        bool can=(any&m.missing)!=0;
        measured.unknown+=can;
        answer.flags[k]=m.veto[k]?1:can?1+STOP:m.hits[k]?2:0;
    }
    if(code) require(at==code->bits);
    return answer;
}
struct Stage {
    std::array<Info,ARMS> rows{};
    Word keys=0,requests=0;
    void print() const{
        std::cout<<"{\"keys\":"<<keys<<",\"requests\":"<<requests<<",\"scope\":[";
        for(int p=0;p<ARMS;++p){
            if(p) std::cout<<",";
            auto& x=rows[p];
            std::cout<<"["<<x.count<<","<<x.unique<<","<<x.known<<","<<x.unknown<<"]";
        }
        std::cout<<"]}";
    }
};

static void replay(const Job& job,std::size_t rank,Stage& three,Stage& five,
                   std::array<Word,ARMS>& fees,std::ifstream& early,std::ofstream& output){
    const int half=int(rank/6%2);
    Registration initial(job);
    auto& order=orders[rank%6];
    std::array<std::array<Decision,ARMS>,2> rules{};
    std::array<Decision,2> withdrawn{},closed{};
    for(int p=0;p<ARMS;++p){
        Packed bits(p,initial,job.width);
        fees[p]+=(bits.bits+7)/8;
        for(int step=0;step<2;++step){
            auto& report=step?five:three;
            int source=order[step?0:1];
            Present confirmed;
            confirmed.missing=(step?1<<half:3)<<(source*2);
            for(int j=0;j<6;++j){
                if(((confirmed.missing>>j)&1) || (!step && j%2==half)) continue;
                std::array<Example,4> page{};
                std::copy_n(job.bundle[j/2].begin()+4*(j%2),4,page.begin());
                confirmed.accept(j,page);
            }
            require((confirmed.live&confirmed.missing)==0);
            rules[step][p]=infer(confirmed,initial.layers,job.width,p,&bits,report.rows[p],true);
            if(p==SLOT_SET){
                Info dummy{};
                withdrawn[step]=infer(confirmed,initial.layers,job.width,p,nullptr,dummy,true);
                closed[step]=infer(confirmed,initial.layers,job.width,p,nullptr,dummy,false);
            }
        }
    }
    for(int step=0;step<2;++step){
        auto& report=step?five:three;
        report.keys+=job.width;
        report.requests+=job.requests.size();
        std::vector<U> prior(3*job.requests.size()),raw;
        raw.reserve(job.requests.size()*5);
        consume(early,prior.data(),prior.size());
        for(std::size_t i=0;i<job.requests.size();++i){
            const auto& q=job.requests[i];
            require(withdrawn[step].predict(q)==prior[3*i+1] && closed[step].predict(q)==STOP);
            Word code=0;
            for(int p=0;p<ARMS;++p){
                U state=rules[step][p].predict(q);
                if(p==DICT) require(state==prior[3*i+1]);
                if(p==SLOT_SET) require(state==prior[3*i+2]);
                require(state==STOP || state==prior[3*i+2]);
                require(prior[3*i+1]==STOP || state==prior[3*i+1]);
                code|=Word(state)<<(2*p);
            }
            for(int b=0;b<5;++b) raw.push_back(U(code>>(8*b)));
        }
        require(bool(output.write(reinterpret_cast<const char*>(raw.data()),raw.size())));
    }
}
}

int main(int argc,char** argv){
    require(argc==4);
    auto data=load(argv[1]);
    std::ifstream earlier(argv[2],std::ios::binary);
    std::ofstream output(argv[3],std::ios::binary);
    require(bool(earlier) && bool(output));
    visibility::Stage a{},b{};
    std::array<Word,visibility::ARMS> price{};
    std::size_t index=0;
    for(const auto& group:data) for(const auto& job:group.jobs)
        visibility::replay(job,index++,a,b,price,earlier,output);
    output.close();
    require(index==2808 && earlier.peek()==EOF && bool(output));
    std::cout<<"{\"three\":";
    a.print();
    std::cout<<",\"five\":";
    b.print();
    std::cout<<",\"bytes\":[";
    for(std::size_t p=0;p<price.size();++p){
        if(p) std::cout<<",";
        std::cout<<price[p];
    }
    std::cout<<"]}\n";
}
