"""Textual invariants of the unchanged public entry points and SQL body."""
def check(doc):
    prefix='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
    def at(which,name):return doc[which]['leaves'][prefix+name+'.rs']
    old=at('prev','directory')
    new=at('current','directory')
    r=at('prev','transport')
    s=at('current','transport')
    def same(x,y,context):
        if x!=y:raise ValueError(context)
    def part(source,a,b):
        i=source.index(a)
        return source[i:source.index(b,i)]
    # Exact acceptance body through confirmation, modulo the return expression.
    a='        check_deadline(deadline)?;\n        record.shape()?;'
    b='            *observed_revision = next;'
    same(part(old,a,b),part(new,a,b),'admission transaction')
    same(part(old,'    pub fn open(path:', '    pub(super) fn accept_verified('),
         part(new,'    pub fn open(path:', '    pub(super) fn accept_verified('),'open and usage')
    same(part(old,'fn metadata(', 'mod deadline_fixture {'),
         part(new,'fn metadata(', 'mod deadline_fixture {'),'metadata CAS schema')
    same(part(old,'            // A still-valid signed old wire', '            let next = if matches!('),
         part(new,'            // A still-valid signed old wire', '            let reusable = match policy'),'row validation')
    same(part(old,'                && now == clock', '            Ok(records)'),
         part(new,'                && now == clock', '            Ok((records, next))'),'floor guards and readback')
    same(r[r.index('pub fn announce_cell_provider('):],
         s[s.index('pub fn announce_cell_provider('):],'TCP and server code')
    same(part(r,'        for slot in 0..MAX_DISCOVERED_PROVIDERS','                match directory.accept_verified('),
         part(s,'        for slot in 0..MAX_DISCOVERED_PROVIDERS','                match reads.accept_verified('),'eligibility')
    same(part(r,'                    &record,\n                    bootstrap.ip(),','    let current: BTreeMap<_, _> = directory'),
         part(s,'                    &record,\n                    bootstrap.ip(),','    // Unsuccessful rounds retain'),'receive lease and acceptance')
    same(r[r.index('    let mut candidates = Vec::new();'):],
         s[s.index('    let mut candidates = Vec::new();'):],'selection, deadlines and server')
