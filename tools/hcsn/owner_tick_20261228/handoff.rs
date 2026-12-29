// Called only by the successor research executable.
// The parent process supplies the frozen parent identity, whole-frame
// digest and input prefix. The ordinary journal never changes identity.
fn from_hex(value:&str)->Result<Digest32,Box<dyn Error>>{
    if value.len()!=64 || !value.is_ascii(){return Err("wrong identity".into());}
    let mut b=[0u8;32];
    for (i,x) in b.iter_mut().enumerate(){*x=u8::from_str_radix(&value[2*i..2*i+2],16)?;}
    Ok(Digest32::from_array(b))
}
fn transfer(store:&mut Store,args:&[String],g:u64)->Result<(),Box<dyn Error>>{
    if g==1 && args.len()==9 {return Ok(());}
    if g!=2 || args.len()!=12 {return Err("invalid transfer".into());}
    let identity=from_hex(&args[9])?;
    let prefix=from_hex(&args[10])?;
    let seal=from_hex(&args[11])?;
    let mut source=Store{identity,directory:store.directory.join("parent"),frozen:store.frozen.clone(),
        current:None,prepared:None,calls:0,interrupt:false};
    source.reopen(8,&args[11],prefix)?;
    store.frozen=source.frozen;
    store.identity=Digest32::of_parts(&[b"generation-handoff-v1",store.identity.as_array(),seal.as_array()]);
    Ok(())
}
