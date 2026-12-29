"""Pinned two-source CJ03 Cell integration. No checkout, build, activation, or network writes."""
import argparse
import difflib
from hashlib import sha1,sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
RECORD=HERE.parents[2]/'research/hcsn_int01_20261229'
HEAD='4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5'
ROBUST='f564ad396e3142fa306b6a40305c6c24b33f539d'
ROOT='hepta-neuron/src/'
UNTOUCHED='''cell cell_binding cell_inference cell_journal_codec cell_journal_transition
cell_journal_transition_tests cell_kernel cell_kernel_compat_tests cell_mixed cell_mixed_journal_tests
cell_population_staged cell_role cell_role_journal_tests cell_role_population_tests cell_types
runtime_types temporal_trace temporal_trace_tests'''.split()
ADAPTED='''lib cell_journal cell_journal_export cell_journal_history cell_journal_readback
cell_journal_tests cell_owner cell_population cell_temporal_journal_tests cell_update'''.split()


def need(ok,why):
    if not ok:
        raise ValueError(why)


def blob(b):
    return sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def read(path,pin):
    need(path.is_file() and not path.is_symlink(),path.name)
    x=path.read_bytes()
    need(blob(x)==pin,path.name)
    return x.decode()


def pins(filename,expected):
    b=(RECORD/filename).read_bytes()
    need(sha256(b).hexdigest()==expected,filename)
    return json.loads(b)


BASE=pins('BASE.json','e76553e3f52ee31b8e96ff5405cd3a935496118a7a6ebba355b671e32b66ab8d')
OTHER=pins('ROBUST.json','15176d49a32a783be507e53d70ba58860043ac1be4f52fe21e3c9119586a5cf7')


def once(s,old,new):
    need(s.count(old)==1,'ambiguous edit '+old)
    return s.replace(old,new)


def span(s,start,end):
    a=s.index(start)
    return s[a:s.index(end,a+len(start))]


def omit(s,start,end):
    return once(s,span(s,start,end),'')


def journal(s,b):
    # Keep the CJ03-only replay dispatcher. Import the same pure validator used by the codec.
    for old,new in [
        ('use crate::JournalAnchor;', 'use crate::CellKernelV1;\nuse crate::JournalAnchor;\nuse crate::SparseConfig;'),
        ('use crate::cell_owner::CellPartitionOwnerV1;', 'use crate::cell_journal_codec::validate_commit;\nuse crate::cell_owner::CellPartitionOwnerV1;'),
        ('struct CellJournalPartitionV1 {','struct CellJournalPartitionV1<K: CellKernelV1 = SparseConfig> {'),
        ('definition: CellDefinitionV1,','definition: CellDefinitionV1<K>,'),
        ('struct CellOwnerJournalV1<W: AnchorWitnessStore>', 'struct CellOwnerJournalV1<W: AnchorWitnessStore, K: CellKernelV1 = SparseConfig>'),
        ('impl<W: AnchorWitnessStore> CellOwnerJournalV1<W>', 'impl<W: AnchorWitnessStore, K: CellKernelV1> CellOwnerJournalV1<W, K>'),
        ('struct ReplayedJournal {','struct ReplayedJournal<K: CellKernelV1> {'),
        ('Result<ReplayedJournal,','Result<ReplayedJournal<K>,'),
        ('impl<W: AnchorWitnessStore> CellStateOwnerV1 for CellOwnerJournalV1<W>',
         'impl<W: AnchorWitnessStore, K: CellKernelV1> CellStateOwnerV1<K> for CellOwnerJournalV1<W, K>'),
        ('admission: CellInferenceAdmissionV1,','admission: CellInferenceAdmissionV1<K>,'),
        ('Option<CellInferenceAdmissionV1>','Option<CellInferenceAdmissionV1<K>>'),
        ('Result<CellOwnerSnapshotV1,','Result<CellOwnerSnapshotV1<K>,'),
        ('proposal: CellStateProposalV1,','proposal: CellStateProposalV1<K>,'),
        ('Result<CellPartitionOwnerV1,','Result<CellPartitionOwnerV1<K>,')]:
        s=once(s,old,new)
    for name in ['check_journal_limits','replay_journal','initial_owner','header']:
        s=once(s,'fn '+name+'(','fn '+name+'<K: CellKernelV1>(')
    s=s.replace('Vec<CellJournalPartitionV1>','Vec<CellJournalPartitionV1<K>>')
    s=s.replace('&[CellJournalPartitionV1]','&[CellJournalPartitionV1<K>]')
    s=s.replace('owner: CellPartitionOwnerV1,','owner: CellPartitionOwnerV1<K>,')
    insert='        let payload = encode_commit('
    return once(s,insert,span(b,'        let checkpoint = validate_commit(',insert)+insert)


def population(s):
    return once(s,'#[path = "cell_decision_input.rs"]\nmod decision_input;\n\n','')


def owner(s):
    s=omit(s,'#[path = "cell_owner_split.rs"]','struct Partition<')
    s=omit(s,'    /// Borrow a completed partition','    pub(crate) fn check_host_queue_age(')
    return ''.join(row for row in s.splitlines(True) if 'lifecycle' not in row)


def history(s):
    s=once(s,'use crate::CellDecisionReceiptV1;', 'use crate::CellCheckpointV1;\nuse crate::CellDecisionReceiptV1;')
    for k in ['CellHistoricalCheckpointV1','CellWitnessedHistoryV1']:
        s=once(s,'pub struct '+k+' {','pub struct '+k+'<K: crate::CellKernelV1 = crate::SparseConfig> {')
    s=s.replace('Vec<CellHistoricalCheckpointV1>','Vec<CellHistoricalCheckpointV1<K>>')
    s=once(s,'partition_snapshot: CellOwnerSnapshotV1,','partition_snapshot: CellOwnerSnapshotV1<K>,')
    s=once(s,'Result<CellWitnessedHistoryV1,','Result<CellWitnessedHistoryV1<K>,')
    return once(s,'impl<W: AnchorWitnessStore> CellOwnerJournalV1<W>',
                'impl<W: AnchorWitnessStore, K: crate::CellKernelV1> CellOwnerJournalV1<W, K>')


def readback(s):
    for old,new in [
        ('pub struct CellOwnerJournalReadbackV1<W: AnchorWitnessStore>',
         'pub struct CellOwnerJournalReadbackV1<W: AnchorWitnessStore, K: crate::CellKernelV1 = crate::SparseConfig>'),
        ('impl<W: AnchorWitnessStore> CellOwnerJournalReadbackV1<W>',
         'impl<W: AnchorWitnessStore, K: crate::CellKernelV1> CellOwnerJournalReadbackV1<W, K>'),
        ('owner: CellPartitionOwnerV1,','owner: CellPartitionOwnerV1<K>,'),
        ('Vec<CellJournalPartitionV1>','Vec<CellJournalPartitionV1<K>>'),
        ('Option<CellInferenceAdmissionV1>','Option<CellInferenceAdmissionV1<K>>'),
        ('Result<CellOwnerSnapshotV1,','Result<CellOwnerSnapshotV1<K>,')]:
        s=once(s,old,new)
    return s


def root(s,b):
    for before,names in [('cell_owner',['cell_kernel','cell_mixed']),('cell_types',['cell_role']),
                         ('weight_edit',['temporal_trace'])]:
        for k in names:
            lines=''.join(r for r in b.splitlines(True) if r.startswith('pub use '+k+'::'))
            need(lines,'exports')
            at='pub use '+before+'::'
            i=s.index(at)
            s=s[:i]+lines+s[i:]
            pos='mod '+before+';'
            s=once(s,pos,'mod '+k+';\n'+pos)
    return s


def proposal(s):
    s=once(s,'pub fn propose_cell_update(', 'pub fn propose_cell_update<K: crate::CellKernelV1>(')
    s=once(s,'definition: &CellDefinitionV1,','definition: &CellDefinitionV1<K>,')
    s=once(s,'owner: &impl CellStateOwnerV1,','owner: &impl CellStateOwnerV1<K>,')
    return s


def compose(main,other):
    def source(directory,table,s):
        key=ROOT+s+'.rs'
        return read(directory/key,table[key])
    def a(s):
        return source(main,BASE,s)
    def b(s):
        return source(other,OTHER,s)
    donor={k:b(k) for k in UNTOUCHED}
    tests=span(b('cell_journal_tests'),'#[path = "cell_role_journal_tests.rs"]','static NEXT:')
    donor.update(
        lib=root(a('lib'),b('lib')),
        cell_journal=journal(a('cell_journal'),b('cell_journal')),
        cell_journal_export=omit(b('cell_journal_export'),'/// In a CJ04','#[derive('),
        cell_journal_history=history(a('cell_journal_history')),
        cell_journal_readback=readback(a('cell_journal_readback')),
        cell_journal_tests=once(a('cell_journal_tests'),'static NEXT:',tests+'static NEXT:'),
        cell_owner=owner(b('cell_owner')),
        cell_population=population(b('cell_population')),
        cell_temporal_journal_tests=omit(b('cell_temporal_journal_tests'),
                   '#[path = "cell_temporal_mem_tests.rs"]','#[test]\nfn role_bound_trace'),
        cell_update=proposal(a('cell_update')))
    need(sorted(donor)==sorted(UNTOUCHED+ADAPTED),'scope')
    return {ROOT+k+'.rs':v for k,v in sorted(donor.items())}


COLD_MARKER='\n#[path = "cell_cold.rs"]\nmod cold;\n'


def export(main,other,learn=False,cold=False):
    need(not cold or learn,'cold requires successor trial')
    source=compose(main,other)
    if learn:
        source[ROOT+'cell_mixed_journal_tests.rs']+='\n#[path = "cell_next_snapshot.rs"]\nmod next_snapshot;\n'
        source[ROOT+'cell_next_snapshot.rs']=(HERE/'cell_next_snapshot.rs').read_text()
    if cold:
        source[ROOT+'cell_next_snapshot.rs']+=COLD_MARKER
        source[ROOT+'cell_cold.rs']=(HERE/'cell_cold.rs').read_text()
    changed={}
    lines=[]
    for path,new in sorted(source.items()):
        previous=read(main/path,BASE[path]) if path in BASE else ''
        need(previous!=new,'unchanged '+path)
        prefix='codex-rs/'+path
        lines += ['diff --git a/'+prefix+' b/'+prefix+'\n']
        if not previous:
            lines+=['new file mode 100644\n']
        lines.extend(difflib.unified_diff(previous.splitlines(True),new.splitlines(True),
                                          fromfile='a/'+prefix if previous else '/dev/null',tofile='b/'+prefix))
        changed[path]=dict(main=BASE.get(path),robust=OTHER.get(path),tree=blob(new.encode()),
                           sha256=sha256(new.encode()).hexdigest(),size=len(new.encode()))
    tree={**BASE,**{k:v['tree'] for k,v in changed.items()}}
    patch=''.join(lines).encode()
    listing=json.dumps(tree,sort_keys=True,separators=(',',':')).encode()
    desc=dict(main=HEAD,robust=ROBUST,base_files=len(BASE),tree_files=len(tree),
              index_sha256=sha256(listing).hexdigest(),patch_sha256=sha256(patch).hexdigest(),files=changed)
    return source,patch,(json.dumps(desc,indent=2)+'\n').encode()


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('main',type=Path)
    args.add_argument('robust',type=Path)
    args.add_argument('output',type=Path)
    args.add_argument('--learn',action='store_true')
    args.add_argument('--cold',action='store_true')
    a=args.parse_args()
    files,delta,index=export(a.main,a.robust,a.learn or a.cold,a.cold)
    a.output.mkdir()
    (a.output/'COMMON.patch').write_bytes(delta)
    (a.output/'TREE.json').write_bytes(index)
    print(len(files),sha256(delta).hexdigest())
