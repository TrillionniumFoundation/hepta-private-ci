// Build one-step counterfactuals from the archived packets, without test labels.
#include "../student_teacher_crossshards/layout.hpp"
#include <map>

namespace notice {
using namespace split;
using L=Layout<1,true>;
using Exact=Receiver<6,Mask>;
using Fields=std::uint16_t;
using Ledger=std::map<std::string,std::array<Word,3>>;
constexpr std::array<unsigned,4> fan={1,2,4,8};

struct Replayed {
    Codes table{};
    int state(U k) const{return table[k];}
    void add(const Example& row){
        for(U k:row.ids) table[k]=U(std::max(1+row.veto,int(table[k])));
    }
};

static Exact full(const Job& job){
    Exact m{};
    for(int i=0;i<6;++i){
        Frame p{};
        send<L>(p,job,i,1,true);
        require(m.receive(p)==APPLIED);
    }
    return m;
}
static Exact changed(const Job& job,const Exact& original,int first,int last){
    Exact result=original;
    for(int i=first;i<=last;++i){
        Frame p{};
        send<L>(p,job,i,2,false);
        require(result.receive(p)==APPLIED);
    }
    return result;
}

static Replayed cold(const Job& job,int source,int half,int shared){
    Replayed r{};
    for(int j=0;j<3;++j) for(int i=0;i<8;++i){
        const auto& row=job.bundle[j][i];
        if(j!=source){r.add(row);continue;}
        if(i/4==half) continue;
        for(U k:row.ids){
            bool lost=false;
            if(shared) for(int x=4*half;x<4*half+4;++x){
                if(x%shared!=i%shared) continue;
                for(U other:job.bundle[source][x].ids) if(k==other) lost=true;
            }
            if(!lost) r.table[k]=U(std::max(1+row.veto,int(r.table[k])));
        }
    }
    return r;
}

template<class A,class B> static Word distance(const A& x,const B& y){
    Word changed=0;
    for(int i=0;i<W;++i) changed+=x.state(U(i))!=y.state(U(i));
    return changed;
}

static void output(std::ofstream& file,std::vector<U>& bytes,
                   const Job& job,const Exact& original,int source,Ledger& amounts){
    auto off=changed(job,original,2*source,2*source+1);
    std::array<Exact,2> right{};
    std::array<std::array<Replayed,4>,2> wrong{};
    for(int h=0;h<2;++h){
        right[h]=changed(job,original,2*source+h,2*source+h);
        require(!distance(right[h],cold(job,source,h,0)));
        std::string suffix=std::to_string(h);
        amounts["before_"+suffix][source]+=distance(right[h],original);
        amounts["whole_"+suffix][source]+=distance(right[h],off);
        for(int z=0;z<4;++z){
            wrong[h][z]=cold(job,source,h,fan[z]);
            amounts["shared"+std::to_string(fan[z])+"_"+suffix][source]+=
                distance(right[h],wrong[h][z]);
        }
    }
    Word diff=distance(right[0],right[1]);
    amounts["conflict"][source]+=diff;
    amounts["models_key_conflict"][source]+=diff!=0;
    Word disagree=0;
    bytes.clear();
    for(std::size_t id=0;id<job.requests.size();++id){
        const auto& q=job.requests[id];
        bool before=predict(original,q),clean=predict(off,q);
        require(before==bool((job.expected[id]>>7)&1));
        require(clean==bool((job.expected[id]>>(7^(1<<source)))&1));
        Fields mask=Fields(before|(clean<<1));
        for(int h=0;h<2;++h){
            bool on=predict(right[h],q);
            mask|=Fields(on<<(2+h));
            for(int z=0;z<4;++z){
                bool bad=predict(wrong[h][z],q);
                mask|=Fields(bad<<(4+2*z+h));
                if(z==3) require(on==bad);
            }
        }
        disagree+=((mask>>2)^(mask>>3))&1;
        bytes.push_back(U(mask));
        bytes.push_back(U(mask>>8));
    }
    amounts["conflict_queries"][source]+=disagree;
    amounts["models_query_conflict"][source]+=disagree!=0;
    require(bool(file.write(reinterpret_cast<const char*>(bytes.data()),bytes.size())));
}

static void display(const Ledger& counts){
    bool comma=false;
    std::cout<<"{";
    for(const auto& pair:counts){
        if(comma) std::cout<<",";
        comma=true;
        const auto& a=pair.second;
        std::cout<<"\""<<pair.first<<"\":["<<a[0]<<","<<a[1]<<","<<a[2]<<"]";
    }
    std::cout<<"}";
}
}

int main(int argc,char** argv){
    require(argc==3);
    const Input input=load(argv[1]);
    std::ofstream file(argv[2],std::ios::binary);
    require(bool(file));
    std::vector<U> bytes;
    std::cout<<"[";
    bool comma=false;
    for(const auto& panel:input){
        notice::Ledger ledger;
        for(const auto& job:panel.jobs){
            auto model=notice::full(job);
            for(int s=0;s<3;++s) notice::output(file,bytes,job,model,s,ledger);
        }
        if(comma) std::cout<<",";
        comma=true;
        notice::display(ledger);
    }
    file.close();
    require(bool(file));
    std::cout<<"]\n";
}
