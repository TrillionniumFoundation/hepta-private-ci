"""Only the copied research example is adapted. Compile using the previous pinned source loader."""
def adapt(files,guard):
    src={k:files[k] for k in EXPECTED}
    for k,h in EXPECTED.items():
        verify(wdigest(src[k].encode())==h,k)
    def change(name,needle,text):
        verify(src[name].count(needle)==1,needle)
        src[name]=src[name].replace(needle,text)
    change('host.rs','(1024,24)|(2048,30)|(2560,38)','(32,2)')
    change('host.rs','interrupt:false};','interrupt:false,permit:None};')
    old,split,_=src['host.rs'].partition('    let journal=directory.join("journal");')
    verify(split,'owner entry')
    src['host.rs']=old+guard
    change('witness.rs','    pub interrupt:bool,','    pub interrupt:bool,\n    pub permit:Option<(String,String)>,')
    change('witness.rs','        if s.interrupt {','        stop_here("crash")?;\n        if s.interrupt {')
    change('witness.rs','        let bytes=s.bytes(next,f);','''        let bytes=s.bytes(next,f);
        let (frame_pin,journal_pin)=s.permit.as_ref().ok_or(WitnessStoreError::Unavailable)?;
        if Digest32::of_bytes(&bytes).to_string()!=*frame_pin ||
           Digest32::of_bytes(&fs::read(s.directory.join("journal"))?).to_string()!=*journal_pin {
            return Err(WitnessStoreError::Conflict);
        }''')
    change('witness.rs','        s.frozen=s.prepared.take().unwrap();','''        stop_here("link")?;
        s.permit=None;
        s.frozen=s.prepared.take().unwrap();''')
    change('control.rs','        s.prepared=Some(next);','''
        let seal=obtain_permit(&s,r,&h,&scores,&next)?;
        s.permit=Some(seal);
        s.prepared=Some(next);''')
    return src
