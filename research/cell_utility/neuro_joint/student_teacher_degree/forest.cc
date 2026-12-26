// Batched independent reductions. Workers only combine elements in the same column.
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

constexpr int n=48;
constexpr int block=128;
using Byte = std::uint8_t;
using Vector = std::array<Byte,block>;
struct Pair { int fd[2]; };
static Pair host[n], edge[n];
static int size[n],width,degree;

static int first(int i) { return i-i%width; }
static bool root(int i) { return i%width==0; }
static int parent(int i) { return first(i)+(i%width-1)/2; }
static int child(int i,int j) {
    const int point=2*(i%width)+1+j;
    return point<width ? first(i)+point : n;
}
static bool put(int fd,const Vector& values) {
    int pos=0;
    while (pos<block) {
        const int sent=send(fd,values.data()+pos,block-pos,MSG_NOSIGNAL);
        if (sent<0 && errno==EINTR) continue;
        if (sent<1) return false;
        pos+=sent;
    }
    return true;
}
static bool get(int fd,Vector& out,int cap) {
    int pos=0;
    while (pos<block) {
        const int got=read(fd,out.data()+pos,block-pos);
        if (got<0 && errno==EINTR) continue;
        if (got<1) return false;
        pos+=got;
    }
    return *std::max_element(out.begin(),out.end())<=cap;
}
static int run(int id,int batches) {
    for (int i=0;i<n;i++) {
        close(host[i].fd[0]);
        if (i!=id) close(host[i].fd[1]);
        if (!root(i)) {
            if (parent(i)!=id) close(edge[i].fd[0]);
            if (i!=id) close(edge[i].fd[1]);
        } else if (degree==31) {
            if (id!=i) close(edge[i].fd[0]);
            if ((id+width)%n!=i) close(edge[i].fd[1]);
        }
    }
    const int owner=host[id].fd[1];
    for (int round=0;round<batches;round++) {
        Vector own,sub[2],outside{};
        if (!get(owner,own,1)) return 10;
        Vector total=own;
        for (int j=0;j<2;j++) {
            const int h=child(id,j);
            if (h>=n) continue;
            if (!get(edge[h].fd[0],sub[j],size[h])) return 11;
            for (int i=0;i<block;i++) total[i]+=sub[j][i];
        }
        if (!root(id)) {
            if (!put(edge[id].fd[1],total) || !get(edge[id].fd[1],outside,degree+1-size[id])) return 12;
        } else if (degree==31) {
            if (!put(edge[id].fd[0],total) || !get(edge[(id+width)%n].fd[1],outside,width)) return 13;
        }
        for (int i=0;i<block;i++) total[i]+=outside[i];
        for (int j=0;j<2;j++) {
            const int h=child(id,j);
            if (h>=n) continue;
            for (int i=0;i<block;i++) sub[j][i]=total[i]-sub[j][i];
            if (!put(edge[h].fd[0],sub[j])) return 14;
        }
        for (int i=0;i<block;i++) total[i]-=own[i];
        if (!put(owner,total)) return 15;
    }
    return 0;
}

int main(int argc,char** argv) {
    if (argc!=3) return 1;
    const int batches=std::atoi(argv[1]);
    degree=std::atoi(argv[2]);
    if (batches<1 || batches>100 || !(degree==1 || degree==3 || degree==7 || degree==15 ||
                                     degree==31 || degree==47)) return 2;
    width=degree==31 ? 16:degree+1;
    for (int i=n-1;i>=0;i--) {
        size[i]++;
        if (!root(i)) size[parent(i)]+=size[i];
        if (socketpair(AF_UNIX,SOCK_STREAM,0,host[i].fd)!=0) return 3;
        if ((!root(i) || degree==31) && socketpair(AF_UNIX,SOCK_STREAM,0,edge[i].fd)!=0) return 4;
    }
    pid_t workers[n];
    for (int i=0;i<n;i++) {
        const pid_t id=fork();
        if (id<0) return 5;
        if (id==0) _exit(run(i,batches));
        workers[i]=id;
    }
    for (int i=0;i<n;i++) {
        close(host[i].fd[1]);
        if (!root(i) || degree==31) {
            close(edge[i].fd[0]);
            close(edge[i].fd[1]);
        }
    }
    bool ok=true;
    for (int k=0;k<batches && ok;k++) {
        Vector row;
        for (int i=0;i<n && ok;i++)
            ok=std::fread(row.data(),1,block,stdin)==block && *std::max_element(row.begin(),row.end())<=1
                && put(host[i].fd[0],row);
        for (int i=0;i<n && ok;i++)
            ok=get(host[i].fd[0],row,degree) && std::fwrite(row.data(),1,block,stdout)==block;
    }
    for (int i=0;i<n;i++) close(host[i].fd[0]);
    for (int i=0;i<n;i++) {
        int status=0;
        if (waitpid(workers[i],&status,0)!=workers[i] || !WIFEXITED(status) || WEXITSTATUS(status)!=0)
            ok=false;
    }
    if (!ok || std::fgetc(stdin)!=EOF || std::fflush(stdout)!=0) return 6;
    return 0;
}
