"""Inject explicit seed context into research copies of the three checked files only."""
ORIGINALS={'runtime.rs':'eb83a9458ab100a12ef6154f21cc59ec7b7f5b4d580d692e9edc0f9328517a5a',
           'runtime_prepared.rs':'5207cc5ef390b5c06c30a571417528cb2155874e03e14e20ba907becfc4419e4',
           'sparse.rs':'c6784f36825e0376d7e6a105ec47ba88de3d42fc0c757d568d245f99d408042d'}


def trial_source(name,original):
    require(raw_digest(original).hex()==ORIGINALS[name],name)
    src=original.decode()
    def replace(old,new):
        nonlocal src
        require(src.count(old)==1,old)
        src=src.replace(old,new)
    if name=='sparse.rs':
        replace('pub struct SparseCheckpoint {','pub struct SparseCheckpoint {\n    next_context: Option<(Digest32,Digest32)>,')
        replace('let mut next = SparseCheckpoint {','let mut next = SparseCheckpoint {\n        next_context: None,')
        replace('self.matches_runtime_context(config_digest, self.predecessor, self.projection_count)',
                'self.expected_next_context().0 == config_digest\n            && self.matches_runtime_context(self.config, self.predecessor, self.projection_count)')
        replace('prior.config != config_digest','prior.expected_next_context().0 != config_digest')
        replace('prior.body != body_digest','prior.expected_next_context().1 != body_digest')
        src+='\n'+seed_rs
    if name=='runtime_prepared.rs':
        replace('checkpoint.body_digest() != body_digest','checkpoint.expected_next_context().1 != body_digest')
    if name=='runtime.rs':
        src+='\n'+bridge_rs
    return src.encode()


def staged_materialize(root,*args):
    materialize(root,*args)
    for name in ORIGINALS:
        path=root/'hepta-neuron/src'/name
        data=trial_source(name,path.read_bytes())
        path.write_bytes(data)
        additions[name]=raw_digest(path.read_bytes()).hex()
