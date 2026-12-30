// In-process Calc worker for *generated fixtures only*. Fixed file names and command allowlist.
#define LOK_USE_UNSTABLE_API
#include <LibreOfficeKit/LibreOfficeKitInit.h>
#include <LibreOfficeKit/LibreOfficeKitEnums.h>
#include <sys/stat.h>
#include <sys/socket.h>
#include <unistd.h>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>

// libseccomp's array API. Block non-local socket creation in all subsequent Kit threads.
extern "C" {
struct ArgCompare { unsigned arg; int op; uint64_t a; uint64_t b; };
void* seccomp_init(uint32_t);
int seccomp_syscall_resolve_name(const char*);
int seccomp_rule_add_array(void*,uint32_t,int,unsigned,const ArgCompare*);
int seccomp_load(void*);
void seccomp_release(void*);
}
using namespace std;
namespace fs=std::filesystem;
void insist(bool ok,const char* label) {
    if(!ok) throw runtime_error(label);
}
void offline() {
    constexpr uint32_t allow=0x7fff0000U, deny_eperm=0x00050001U;
    constexpr int not_equal=1;
    const ArgCompare cmp={0,not_equal,AF_UNIX,0};
    void* ctx=seccomp_init(allow);
    insist(ctx && seccomp_rule_add_array(ctx,deny_eperm,seccomp_syscall_resolve_name("socket"),1,&cmp)==0 &&
           seccomp_load(ctx)==0,"network isolation");
    seccomp_release(ctx);
}
struct Result {
    mutex gate;
    condition_variable ready;
    string command,reply;
};
static Result result;
static void callback(int type,const char* data,void*) {
    if(type==LOK_CALLBACK_UNO_COMMAND_RESULT && data) {
        lock_guard<mutex> l(result.gate);
        if(!result.command.empty() && string(data).find(result.command)!=string::npos) {
            result.reply=data;
            result.ready.notify_all();
        }
    }
}
bool post(LibreOfficeKitDocument* d,const string& name,const string& args) {
    {
        lock_guard<mutex> l(result.gate);
        result.reply.clear();
        result.command=name;
    }
    d->pClass->postUnoCommand(d,name.c_str(),args.c_str(),true);
    unique_lock<mutex> l(result.gate);
    insist(result.ready.wait_for(l,chrono::seconds(10),[]{ return !result.reply.empty(); }),"UNO timeout");
    result.command.clear();
    if(result.reply.find("\"success\": true")!=string::npos) return true;
    insist(result.reply.find("\"success\": false")!=string::npos,"unknown UNO status");
    return false;
}
string selected(LibreOfficeKitDocument* d) {
    char *mime=nullptr;
    char *value=d->pClass->getTextSelection(d,"text/plain;charset=utf-8",&mime);
    insist(value && strlen(value)<4096,"selection");
    string s(value);
    free(value);
    free(mime);
    while(!s.empty() && (s.back()=='\n'||s.back()=='\r')) s.pop_back();
    return s;
}
string go(LibreOfficeKitDocument* d,const string& target) {
    string args="{\"ToPoint\":{\"type\":\"string\",\"value\":\""+target+"\"}}";
    insist(post(d,".uno:GoToCell",args),"go to cell");
    return selected(d);
}
string hexBytes(const string& s) {
    const char* alphabet="0123456789abcdef";
    string out;
    for(unsigned char c:s) {out+=alphabet[c>>4];out+=alphabet[c&15];}
    return out;
}
void save(LibreOfficeKitDocument* d,const string& root,const string& path) {
    insist(!fs::exists(path) && d->pClass->saveAs(d,(root+path).c_str(),"xlsx",nullptr)==1 &&
           fs::is_regular_file(path),"save as");
}
int main(int argc,char** argv) {
  try {
    insist(argc==3 && (string(argv[2])=="editor" || string(argv[2])=="reader"),"arguments");
    const bool edit=string(argv[2])=="editor";
    struct stat st{};
    insist(stat(".",&st)==0 && st.st_uid==getuid() && (st.st_mode&0777)==0700 &&
           fs::current_path().filename().string().rfind("organ-loop-",0)==0 &&
           fs::is_regular_file("owned.fixture"),"private fixture only");
    offline();
    const string root="file://"+fs::current_path().string()+"/";
    const string profile=root+argv[2];
    auto kit=lok_init_2(argv[1],profile.c_str());
    insist(kit!=nullptr,"LOKit init");
    char *version=kit->pClass->getVersionInfo(kit);
    insist(version && string(version).find("2c87e51eeaa2b413ff4ae097b2705eea1995d8e5")!=string::npos,"build id");
    cout<<"READY "<<hexBytes(version)<<endl;
    free(version);
    LibreOfficeKitDocument* d=nullptr;
    string op,base,before,cell;
    int stage=0;
    while(cin>>op) {
        if(op=="open") {
            int id=-1,variant=-1;
            cin>>id>>variant;
            insist(!d && 0<=id && id<100 && (edit ? variant==0 : (variant==1 || variant==2)),"open scope");
            base="sheet"+to_string(id);
            string path=base+((variant==0)?".xlsx":(variant==1?".edited.xlsx":".undo.xlsx"));
            insist(fs::is_regular_file(path) && !fs::is_symlink(path),"not a fixture");
            d=kit->pClass->documentLoad(kit,(root+path).c_str());
            insist(d && d->pClass->getDocumentType(d)==LOK_DOCTYPE_SPREADSHEET,"load Calc");
            d->pClass->initializeForRendering(d,"{}");
            d->pClass->registerCallback(d,callback,nullptr);
            string matrix=go(d,"A1:E8");
            stage=0;
            cout<<"TABLE "<<hexBytes(matrix)<<endl;
        } else if(op=="set") {
            int ix=-1,n=-1;
            cin>>ix>>n;
            insist(edit && d && stage==0 && 0<=ix && ix<18 && 100<=n && n<1000,"update scope");
            cell=string(1,char('B'+ix%3))+to_string(ix/3+2);
            before=go(d,cell);
            string value=to_string(n);
            insist(!before.empty() && before!=value && d->pClass->paste(d,"text/plain;charset=utf-8",
                   value.c_str(),value.size()),"numeric paste");
            insist(go(d,cell)==value,"paste readback");
            save(d,root,base+".edited.xlsx");
            stage=1;
            cout<<"SAVED "<<cell<<" "<<before<<" "<<value<<endl;
        } else if(op=="undo") {
            insist(edit && d && stage==1,"undo scope");
            bool success=post(d,".uno:Undo","{}");
            insist(go(d,cell)==before,"undo readback");
            save(d,root,base+".undo.xlsx");
            stage=2;
            cout<<"UNDONE "<<int(success)<<endl;
        } else if(op=="close"){
            insist(d && stage!=1,"unresolved write");
            d->pClass->destroy(d);
            d=nullptr;
            cout<<"CLOSED"<<endl;
        } else if(op=="quit") {
            insist(!d,"unclosed sheet");
            kit->pClass->destroy(kit);
            cout<<"DONE"<<endl;
            return 0;
        } else {
            throw runtime_error("command");
        }
    }
  } catch(const exception& e) {
    cerr<<"fixture error: "<<e.what()<<endl;
  }
  return 1;
}
