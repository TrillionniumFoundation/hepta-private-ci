// Unit-cost positive STRIPS. Nothing in the search knows action, domain or object names.
// Greedy search by relaxed plan length, prefer the first relaxed actions on ties.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <queue>
#include <set>
#include <vector>
using namespace std;
using List=vector<int>;
using State=vector<uint64_t>;
struct Action{List pre,add,del,neg;};
struct Node{State s; int parent,op,depth;};
struct Next{
    int h,tie,index;
    bool operator<(const Next& b) const {
        if (h!=b.h) return h>b.h;
        if (tie!=b.tie) return tie>b.tie;
        return index < b.index;
    }
};
static bool has(const State& s,int x){return (s[x/64]>>(x%64))&1;}
static void put(State& s,int x){s[x/64]|=uint64_t(1)<<(x%64);}
static List readlist(){
    int n; cin>>n;List u(n); for(auto &x:u) cin>>x;
    return u;
}
static int heuristic(const State& s,int n,const vector<Action>& rules,const List& goal,List* favored){
    // Shortest relaxed levels. Within each level prefer the cheapest prerequisites.
    List level(n,-1),via(n,-1),difficulty(n,0);
    int left=0;
    for(int i=0;i<n;i++) if(has(s,i)) level[i]=0;
    for(int g:goal) if(level[g]<0) left++;
    if(!left) return 0;
    for(int k=1;left;k++){
        bool changed=false;
        for(int j=0;j<(int)rules.size();j++){
            const Action& a=rules[j];
            bool ready=true;int cost=0;
            for(int p:a.pre){
                if(level[p]<0 || level[p]>=k){ready=false;break;}
                cost+=level[p];
            }
            if(!ready) continue;
            for(int x:a.add){
                if(level[x]<0){
                    changed=true;level[x]=k;via[x]=j;difficulty[x]=cost;
                }else if(level[x]==k && difficulty[x]>cost){
                    via[x]=j;difficulty[x]=cost;
                }
            }
        }
        if(!changed) return -1;
        left=0;
        for(int g:goal) if(level[g]<0) left++;
    }
    priority_queue<pair<int,int>> work;
    for(int g:goal) if(level[g]) work.push({level[g],g});
    int result=0;
    while(!work.empty()){
        int x=work.top().second;work.pop();
        if(!level[x]) continue;
        int j=via[x];
        if(favored && level[x]==1) favored->push_back(j);
        for(int p:rules[j].pre) if(level[p]>0) work.push({level[p],p});
        for(int p:rules[j].add) level[p]=0;
        result++;
    }
    return result;
}
int main(){
    ios::sync_with_stdio(false);
    int n,m,cap;
    if(!(cin>>n>>m>>cap)) return 1;
    State s((n+63)/64);
    for(int p:readlist()) put(s,p);
    List goal=readlist();
    vector<Action> actions;
    for(int i=0;i<m;i++) actions.push_back({readlist(),readlist(),readlist(),readlist()});
    if(!cin) return 1;
    set<State> visited{s};
    vector<Node> nodes{{s,-1,-1,0}};
    priority_queue<Next> q;
    int h=heuristic(s,n,actions,goal,nullptr);
    if(h>=0) q.push({h,0,0});
    int expanded=0;
    while(!q.empty()){
        Next cur=q.top();q.pop();
        if(!cur.h){
            List plan;
            for(int k=cur.index;k;k=nodes[k].parent) plan.push_back(nodes[k].op);
            cout<<expanded<<" 1";
            for(auto it=plan.rbegin();it!=plan.rend();++it) cout<<' '<<*it;
            cout<<'\n';return 0;
        }
        if(expanded>=cap) break;
        Node v=nodes[cur.index];
        if(v.depth>=256) continue;
        expanded++;
        List good;
        heuristic(v.s,n,actions,goal,&good);
        for(int j=0;j<m;j++){
            const auto& a=actions[j];
            bool ok=true;
            for(int x:a.pre) if(!has(v.s,x)){ok=false;break;}
            if(!ok) continue;
            for(int x:a.neg) if(has(v.s,x)){ok=false;break;}
            if(!ok) continue;
            State t=v.s;
            for(int x:a.del) t[x/64]&=~(uint64_t(1)<<(x%64));
            for(int x:a.add) put(t,x);
            if(!visited.insert(t).second) continue;
            int z=heuristic(t,n,actions,goal,nullptr);
            if(z<0) continue;
            int pref=(find(good.begin(),good.end(),j)==good.end());
            q.push({z,pref,(int)nodes.size()});
            nodes.push_back({move(t),cur.index,j,v.depth+1});
        }
    }
    cout<<expanded<<" 0\n";
}
