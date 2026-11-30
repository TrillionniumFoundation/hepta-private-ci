// C++17 counted suffix dictionaries. Source windows occupy 21 targets plus their preceding byte.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

using std::size_t;
using Key=std::uint64_t;
using Count=std::uint32_t;
using Map=std::unordered_map<Key,Count>;
using Clock=std::chrono::steady_clock;
constexpr int width=21, depth=7;
const int caps[]={0,256,1536,4096,7168,8192,8192,8959};
struct Node { int size; Key key; Count parent; };
using Dict=std::vector<Map>;

template<class T> std::vector<T> read_data(const std::string &path) {
    std::ifstream input(path,std::ios::binary|std::ios::ate);
    if(!input) throw std::runtime_error("open "+path);
    const size_t bytes=input.tellg();
    if(bytes%sizeof(T)) throw std::runtime_error("length "+path);
    std::vector<T> data(bytes/sizeof(T));input.seekg(0);
    input.read(reinterpret_cast<char*>(data.data()),bytes);
    if(!input) throw std::runtime_error("read "+path);
    return data;
}
template<class T> void write_data(const std::string &path,const std::vector<T>& data) {
    std::ofstream output(path,std::ios::binary);
    output.write(reinterpret_cast<const char*>(data.data()),data.size()*sizeof(T));
    if(!output) throw std::runtime_error("write "+path);
}
Key mask(int k) {return (Key(1)<<(8*k))-1;}
Count longest(const Dict& dict,Key key,int available) {
    for(int k=std::min(available,depth);k>0;--k) {
        auto it=dict[k].find(key&mask(k));
        if(it!=dict[k].end())return it->second;
    }
    return 0;
}
void fit(const std::string& raw,const std::string& weights,const std::string& prefix) {
    const auto data=read_data<unsigned char>(raw);
    const auto w=read_data<Count>(weights);
    if(w.size()!=(data.size()-1)/width) throw std::runtime_error("window count");
    Dict dict(depth+1);
    std::vector<Node> nodes{{0,0,0}};
    for(int k=1;k<=depth;k++) {
        Map frequencies;
        for(size_t row=0;row<w.size();row++) {
            if(!w[row])continue;
            Key seq=0;
            for(int j=0;j<width;j++) {
                seq=(seq<<8)|data[row*width+j];
                if(j+1>=k)frequencies[seq&mask(k)]+=w[row];
            }
        }
        std::vector<std::pair<Key,Count>> ranked(frequencies.begin(),frequencies.end());
        const auto compare=[](const auto& a,const auto& b){
            return a.second!=b.second?a.second>b.second:a.first<b.first;
        };
        const auto kept=std::min(size_t(caps[k]),ranked.size());
        std::partial_sort(ranked.begin(),ranked.begin()+kept,ranked.end(),compare);
        for(size_t j=0;j<kept;j++) {
            const Key key=ranked[j].first;
            const Count parent=longest(dict,key,k-1),id=nodes.size();
            nodes.push_back({k,key,parent});dict[k].emplace(key,id);
        }
    }
    std::vector<Count> counts(nodes.size()*256,0);
    for(size_t row=0;row<w.size();row++) {
        if(!w[row])continue;
        Key seq=0;
        for(int j=0;j<width;j++) {
            seq=(seq<<8)|data[width*row+j];
            const auto next=data[width*row+j+1];
            counts[next]+=w[row];
            for(int k=1;k<=std::min(j+1,depth);k++) {
                const auto it=dict[k].find(seq&mask(k));
                if(it!=dict[k].end())counts[256*it->second+next]+=w[row];
            }
        }
    }
    std::ofstream keys(prefix+".tsv");
    for(auto row:nodes)keys<<row.size<<'\t'<<row.key<<'\t'<<row.parent<<'\n';
    write_data(prefix+".counts",counts);
    std::cout<<"nodes "<<nodes.size()<<std::endl;
}
void index(const std::string& raw,const std::string& prefix,const std::string& out) {
    auto bytes=read_data<unsigned char>(raw);
    std::ifstream keys(prefix+".tsv");
    Dict dict(depth+1);int len;Key key;Count parent,id=0;
    while(keys>>len>>key>>parent){dict[len][key]=id++;}
    if(!id)throw std::runtime_error("empty dictionary");
    const size_t rows=(bytes.size()-1)/width;
    std::vector<Count> q(rows*width);
    for(size_t i=0;i<rows;i++) {
        Key seq=0;
        for(int j=0;j<width;j++) {
            const size_t pos=i*width+j;
            seq=(seq<<8)|bytes[pos];q[pos]=longest(dict,seq,j+1);
        }
    }
    write_data(out,q);
}
int main(int argc,char** argv) {
    if(argc!=5)throw std::runtime_error("expected fit|index and three paths");
    const auto start=Clock::now();
    if(std::string(argv[1])=="fit")fit(argv[2],argv[3],argv[4]);
    else if(std::string(argv[1])=="index")index(argv[2],argv[3],argv[4]);
    else throw std::runtime_error("mode");
    std::cout<<std::chrono::duration<double>(Clock::now()-start).count()<<" seconds"<<std::endl;
}
