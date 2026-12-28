// Distributed feature injections, one learned coefficient per class per station.
#define main replay_check
#include "../graded/chain.cpp"
#undef main
#include <array>
#include <vector>

int main(){
    if(std::numeric_limits<Real>::digits<64||fread(table,8,4096*8,stdin)!=4096*8)return 1;
    double scale;
    if(fread(&scale,8,1,stdin)!=1 || !(scale>0))return 2;
    std::array<double,depth> row;
    std::vector<std::array<double,depth>> rows;
    while(fread(row.data(),8,depth,stdin)==depth)rows.push_back(row);
    if(rows.empty() || rows.size()>4096)return 3;
    const Real base[]={0.L,-.5L};
    Real offset[2];
    for(int k=0;k<2;k++)offset[k]=receive(late(base[k]).first,1).first;
    std::vector<std::array<double,4>> record(rows.size());
    #pragma omp parallel for schedule(dynamic,4)
    for(int n=0;n<int(rows.size());n++){
        Real u=0,largest=0,g=1,peak=0;
        for(int i=0;i<depth;i++){
            int k=i%2;
            auto z=late(u);
            auto q=receive(z.first,1);
            Real j=q.second*z.second;
            peak=std::max(peak,std::abs(j-1));
            if(i>0)g*=j;
            Real delta=q.first-offset[k]+scale*Real(rows[n][i]);
            largest=std::max(largest,std::abs(delta));
            u=base[1-k]+delta;
        }
        record[n]={double(u/scale),double(largest),double(g),double(peak)};
    }
    if(fwrite(record.data(),sizeof(record[0]),record.size(),stdout)!=record.size())return 4;
    return 0;
}
