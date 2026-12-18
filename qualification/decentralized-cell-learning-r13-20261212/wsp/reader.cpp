// Local, separate-process verifier of synthetic fixed-point proposals, little endian.
// This executable never dispatches actions.
#include <array>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <vector>
namespace {
constexpr int width=318;
constexpr int64_t limit=int64_t(8)<<24;
using row=std::array<int64_t,width>;
using mask=std::array<uint64_t,width>;
using result=std::array<int64_t,27>;
struct Branch{
    mask keys{};
    std::array<row,31> w{};
    bool read(std::ifstream& f){
        f.read(reinterpret_cast<char*>(keys.data()),sizeof keys);
        if(!f)return false;
        for(int j=0;j<width;j++){
            if(j<61&&keys[j]!=(uint64_t(1)<<j))return false;
            if(j==61&&keys[j])return false;
            if(j>61&&(keys[j]>>61||__builtin_popcountll(keys[j])!=2))return false;
        }
        for(int k=0;k<31;k++){
            f.read(reinterpret_cast<char*>(w[k].data()),sizeof(row));
            if(!f)return false;
            int64_t lower=0,upper=0;
            for(auto v:w[k]){
                if(v < -limit||v>limit)return false;
                if((k==14||k==15||k==29||k==30)&&v!=0)return false;
                if(v>0)upper+=v;
                else lower+=v;
            }
            if(lower < -limit||upper>limit)return false;
        }
        return true;
    }
    result score(uint64_t x)const{
        result r{};
        for(int i=0;i<width;i++)if((keys[i]&x)==keys[i]){
            for(int j=0;j<27;j++)r[j]+=w[j+(j>=14?2:0)][i];
        }
        return r;
    }
};
}
int main(int argc,char** argv){
    if(argc!=2)return 1;
    uint64_t generation=0,req[2];
    std::array<Branch,2> table{};
    while(std::cin.read(reinterpret_cast<char*>(req),sizeof req)){
        if(req[1]>15607)return 2;
        std::vector<uint64_t> x(req[1]);
        if(!std::cin.read(reinterpret_cast<char*>(x.data()),x.size()*sizeof(uint64_t)))return 3;
        for(auto v:x)if(v>>61)return 4;
        std::ifstream f(argv[1],std::ios::binary);
        uint64_t g=0;
        f.read(reinterpret_cast<char*>(&g),sizeof g);
        if(!f||g<=generation||g!=req[0]||!table[0].read(f)||!table[1].read(f)||f.peek()!=EOF){
            uint64_t fail=0;
            std::cout.write(reinterpret_cast<char*>(&fail),8).flush();
            continue;
        }
        generation=g;
        std::cout.write(reinterpret_cast<char*>(&g),8);
        for(auto v:x){
            auto z=table[(v>>47)&1].score(v);
            std::cout.write(reinterpret_cast<char*>(z.data()),sizeof z);
        }
        std::cout.flush();
    }
}
