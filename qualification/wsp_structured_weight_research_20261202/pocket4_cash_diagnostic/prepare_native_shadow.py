"""Prepare a source-bound, offline C++ diagnosis; no broker/runtime execution.

The production JSON parser body, parser helpers, event type, economics type and
cash catch-up body are extracted verbatim. A second copy adds only the source
line of reason assignment. Both copies must return the same result and map.
"""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path('/tmp/wsp-20a6-root-recovery/pocket_cash_source')
SNAPSHOT = ROOT / 'actual_snapshot_v1'
OUT = ROOT / 'native_shadow_v1'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def block(text, start, end):
    begin = text.index(start)
    finish = text.index(end, begin) + len(end)
    return text[begin:finish]


def main():
    OUT.mkdir(exist_ok=True)
    assert not any(OUT.iterdir()), 'never overwrite a prepared source or result'
    manifest = json.loads((SNAPSHOT / 'MANIFEST.json').read_bytes())
    for name, spec in manifest['members'].items():
        data = (SNAPSHOT / name).read_bytes()
        assert len(data) == spec['bytes'] and sha(data) == spec['sha256']
    sources = SNAPSHOT / 'source/HeptaTrade'
    journal = (sources / 'oms_journal.cpp').read_text()
    event_header = (sources / 'oms_journal.h').read_text()
    original = (sources / 'execution/ib_paper_fx_cash_restart_catchup.cpp').read_text()
    assert sha(original.encode()) == 'ec1a2a010af230b3b166ac4c8c1926c53647eb92244a940267cdfca2f8f0e916'
    economics_path = sources / 'execution/ib_economic_evidence.h'
    economics_bytes = economics_path.read_bytes()
    expected_economics = '69b7cccbd8eb72a40d31814e3b6fa10ae2500f361f9442c94ab829600d2fb515'
    if sha(economics_bytes) != expected_economics:
        assert economics_bytes.endswith(b'\n') and sha(economics_bytes[:-1]) == expected_economics
        economics_bytes = economics_bytes[:-1]
    economics = economics_bytes.decode()
    config_header = (ROOT / 'ib_paper_execution_runtime_config.h').read_text()
    context_header = (sources / 'execution/ib_paper_fx_cash_restart_catchup.h').read_text()
    event = block(event_header, 'struct OmsJournalEvent {', '\n};')
    baseline = block(config_header, 'struct IbPaperFxCashBaseline\n{', '\n};')
    context = block(context_header, 'struct IbPaperFxCashRestartCatchUpContext\n{', '\n};')
    helpers = block(journal, 'struct JsonField\n{', '\n} // namespace')
    helpers = helpers[:helpers.rindex('\n} // namespace')]
    parser = journal[journal.index('bool OmsJournal::ParseJsonLine('):]
    assert parser.rstrip().endswith('}')
    original_body = original.replace('#include "ib_paper_fx_cash_restart_catchup.h"',
                                     '// Original shared header types supplied above.', 1)
    assert original_body != original
    instrumented, replacements = re.subn(r'(reason = "[A-Z0-9_]+";)',
                                         r'\1 failure_line = __LINE__;', original_body)
    assert replacements == 14, 'all and only reason assignments are instrumented'
    base_lines = (SNAPSHOT / 'private/BASELINE.txt').read_text().splitlines()
    checkpoint_lines = (SNAPSHOT / 'private/RESTART_ATTESTATION.txt').read_text().splitlines()
    assert base_lines[0] == 'HFX1' and checkpoint_lines[0] == 'HFXR1'
    for lines, count in ((base_lines, 8), (checkpoint_lines, 9)):
        for line in lines[1:]:
            if line:
                fields = line.split('|')
                assert len(fields) == count and fields[-1] == 'sha256:' + sha(line[:line.rfind('|')].encode())
    includes = '''#include <algorithm>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <locale>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <utility>
'''
    combined = includes + economics.replace('#pragma once', '// original header pragma elided') + '\n' + event + '\n' + baseline + '\n' + context
    combined += '\nclass OmsJournal { public: static const int kSchemaVersion=4; static bool ParseJsonLine(const std::string&, OmsJournalEvent&); };\n'
    combined += '\nnamespace {\n' + helpers + '\n}\n' + parser
    combined += '\nnamespace original_native {\n#line 1 "original_catchup.cpp"\n' + original_body + '\n}\n'
    combined += '\nnamespace diagnostic_native {\nint failure_line=0;\n#line 1 "original_catchup.cpp"\n' + instrumented + '\n}\n'
    combined += '\n#line 1 "offline_shadow_main.cpp"\n' + MAIN
    (OUT / 'shadow.cpp').write_text(combined)
    record = {'schema': 'hepta.cash-original-cpp-shadow.preparation.v1',
        'source_commit': manifest['source_commit'], 'snapshot_archive_sha256': '88b147b788ace2c8e060420503274b2d8610b70eb3e5868594c65b23ea96287c',
        'capture_manifest_sha256': sha((SNAPSHOT/'MANIFEST.json').read_bytes()),
        'preparer_sha256': sha(Path(__file__).read_bytes()), 'generated_cpp_sha256': sha(combined.encode()),
        'whole_original_catchup_sha256': sha(original.encode()), 'economic_header_sha256': expected_economics,
        'original_parser_body_sha256': sha(parser.encode()), 'original_parser_helpers_sha256': sha(helpers.encode()),
        'original_event_type_sha256': sha(event.encode()), 'original_baseline_type_sha256': sha(baseline.encode()),
        'original_context_type_sha256': sha(context.encode()), 'reason_assignment_instrumentations': replacements,
        'actual_count_expected': 3, 'negative_controls': ['wrong acceptance trace', 'wrong accepted side', 'missing baseline'],
        'scope': 'Offline original parser on the three time/source/type-selected original records and original pure catch-up function. Not full daemon replay, broker reconciliation, or a production fix.',
        'limits': {'compile_wall_seconds': 30, 'single_harness_wall_seconds': 5},
        'production_files_modified': 0, 'broker_connections': 0}
    (OUT/'PROTOCOL_FROZEN.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print(json.dumps(record,sort_keys=True))


MAIN = r'''
void Require(bool value,const char* reason) { if(!value) throw std::runtime_error(reason); }
std::string ReadWhole(const std::string& path) { std::ifstream f(path,std::ios::binary); Require(bool(f),"input absent"); return std::string(std::istreambuf_iterator<char>(f),{}); }
std::vector<std::string> Split(const std::string& value) {
    std::vector<std::string> out;std::size_t begin=0;
    for(;;) { auto pos=value.find('|',begin);out.push_back(value.substr(begin,pos==std::string::npos?pos:pos-begin));if(pos==std::string::npos)break;begin=pos+1; }
    return out;
}
double Number(const std::string& s) { std::istringstream in(s);in.imbue(std::locale::classic());double x=0;in>>x;Require(!in.fail()&&in.eof()&&std::isfinite(x),"finite complete numeric field");return x; }
std::uint64_t TimeValue(const std::string& s) { Require(!s.empty()&&s.find_first_not_of("0123456789")==std::string::npos,"strict timestamp");std::size_t used=0;auto t=std::stoull(s,&used);Require(used==s.size()&&t>0,"positive complete timestamp");return t; }
bool SameDouble(double a,double b) { return std::memcmp(&a,&b,sizeof(double))==0; }
bool Same(const std::map<std::string,IbPaperFxCashBaseline>& a,const std::map<std::string,IbPaperFxCashBaseline>& b) {
    if(a.size()!=b.size())return false;
    for(const auto& [k,x]:a){auto it=b.find(k);if(it==b.end())return false;const auto& y=it->second;
        if(x.account!=y.account||x.instrument!=y.instrument||x.currency!=y.currency||x.proof!=y.proof||x.observedAtMs!=y.observedAtMs||
           !SameDouble(x.baselineCashBalance,y.baselineCashBalance)||!SameDouble(x.observedCashBalance,y.observedCashBalance)||!SameDouble(x.campaignExecutionDelta,y.campaignExecutionDelta))return false;}
    return true;
}
int main(int argc,char** argv) {
 try {
    Require(argc==2,"one private snapshot directory");std::string path=argv[1];
    JsonFields config;Require(JsonObjectParser(ReadWhole(path+"/private/SELECTED_CONTEXT.json")).Parse(config),"context JSON");
    auto field=[&](const char* key){std::string s;Require(ReadString(config,key,s),"context string");return s;};
    IbPaperFxCashRestartCatchUpContext c;
    c.toolSource="agent.tool:"+field("HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID");c.brokerSource="agent:"+field("HEPTA_IB_EXECUTION_GATEWAY_AGENT_ID");
    c.account=field("HEPTA_IB_PAPER_ACCOUNT");c.executionDomain=field("HEPTA_IB_EXECUTION_DOMAIN_ID");if(c.executionDomain.empty())c.executionDomain="PAPER";
    c.maxGrossPosition=Number(field("HEPTA_IB_PAPER_MAX_GROSS_POSITION"));
    auto cid=field("HEPTA_IB_PAPER_CLIENT_ID");std::size_t used=0;c.brokerClientId=std::stoi(cid,&used);Require(used==cid.size(),"complete client id");
    std::map<std::string,IbPaperFxCashBaseline> initial,base;
    std::istringstream original_file(ReadWhole(path+"/private/BASELINE.txt"));std::string line;
    Require(bool(std::getline(original_file,line))&&line=="HFX1","baseline header");
    while(std::getline(original_file,line)) { if(line.empty())continue;auto f=Split(line);Require(f.size()==8,"baseline eight fields");
        IbPaperFxCashBaseline b;b.account=f[0];b.instrument=f[1];b.currency=f[2];b.baselineCashBalance=Number(f[3]);b.observedCashBalance=Number(f[4]);b.campaignExecutionDelta=Number(f[5]);b.observedAtMs=TimeValue(f[6]);b.proof=f[7];
        Require(initial.emplace(b.instrument,b).second,"unique baseline");}
    std::istringstream checkpoint(ReadWhole(path+"/private/RESTART_ATTESTATION.txt"));Require(bool(std::getline(checkpoint,line))&&line=="HFXR1","checkpoint header");
    while(std::getline(checkpoint,line)) { if(line.empty())continue;auto f=Split(line);Require(f.size()==9,"checkpoint nine fields");
        auto it=initial.find(f[1]);Require(it!=initial.end(),"checkpoint known CASH baseline");auto b=it->second;
        Require(f[0]==b.account&&f[2]==b.currency&&f[7]==b.proof,"checkpoint original identity/proof");
        Require(std::fabs(Number(f[3])-b.baselineCashBalance)<=1e-6,"checkpoint original amount");
        b.observedCashBalance=Number(f[4]);b.campaignExecutionDelta=Number(f[5]);auto t=TimeValue(f[6]);Require(t>=b.observedAtMs,"checkpoint not stale");b.observedAtMs=t;
        Require(std::fabs(b.baselineCashBalance+b.campaignExecutionDelta-b.observedCashBalance)<=1e-6,"checkpoint cash arithmetic");
        Require(base.emplace(b.instrument,b).second,"unique checkpoint");}
    Require(base.size()==initial.size(),"complete checkpoint set");
    std::vector<OmsJournalEvent> events;std::istringstream rows(ReadWhole(path+"/private/RELEVANT_ORIGINAL_LINES.jsonl"));
    while(std::getline(rows,line)) { if(line.empty())continue;OmsJournalEvent e;Require(OmsJournal::ParseJsonLine(line,e),"original native record parser");
        Require(base.count(e.instrument)==1,"all actual selected events belong to attested CASH baseline; no crypto branch");events.push_back(e);}
    Require(events.size()==3,"all three original records");
    auto a=base,b=base;std::string ra,rb;
    const bool ok=original_native::ApplyIbPaperFxCashRestartCatchUp(events,c,a,ra);
    const bool diagnosed=diagnostic_native::ApplyIbPaperFxCashRestartCatchUp(events,c,b,rb);
    Require(ok==diagnosed&&ra==rb&&Same(a,b),"diagnostic instrumentation outcome unchanged");
    Require(!ok&&Same(a,base)&&Same(b,base),"actual failure leaves complete baseline unchanged");
    std::size_t acceptance=events.size();for(std::size_t i=0;i<events.size();++i)if(events[i].eventType=="broker_order_accepted")acceptance=i;
    Require(acceptance<events.size(),"actual accepted record present");
    auto altered=events;altered[acceptance].traceId+="__MISMATCH_CONTROL";auto ca=base;std::string cr;
    Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(altered,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"&&Same(ca,base),"trace rejection control");
    altered=events;altered[acceptance].side="INVALID_CONTROL";ca=base;
    Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(altered,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_ACCEPTANCE_INVALID"&&Same(ca,base),"side rejection control");
    ca.clear();Require(!original_native::ApplyIbPaperFxCashRestartCatchUp(events,c,ca,cr)&&cr=="IB_FX_CASH_RESTART_CATCHUP_BASELINE_INVALID"&&ca.empty(),"absent baseline rejection control");
    std::cout<<"{\"status\":\"PASS_OFFLINE_DIAGNOSIS\",\"actual_native_accepted\":false,\"reason\":\""<<ra<<"\",\"original_reason_line\":"<<diagnostic_native::failure_line
             <<",\"native_parser_records\":3,\"original_function_actual_calls\":1,\"instrumented_actual_calls\":1,\"negative_controls_passed\":3,\"baseline_bits_unchanged\":true,\"broker_connections\":0,\"production_files_modified\":0}"<<std::endl;
    return 0;
 } catch(const std::exception& e) { std::cerr<<e.what()<<std::endl;return 2; }
}
'''


if __name__ == '__main__':
    main()
