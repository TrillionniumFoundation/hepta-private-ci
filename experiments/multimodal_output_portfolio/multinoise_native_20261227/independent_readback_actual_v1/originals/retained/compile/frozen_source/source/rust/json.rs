//! Small bounded canonical ASCII JSON subset. Numerical data use hex strings.
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq)]
pub enum V { Null, Bool(bool), U(u64), S(String), A(Vec<V>), O(BTreeMap<String,V>) }
pub fn s(x: impl Into<String>) -> V { V::S(x.into()) }
pub fn obj(entries: Vec<(&str,V)>) -> V {
    V::O(entries.into_iter().map(|(k,v)|(k.to_owned(),v)).collect())
}
impl V {
    pub fn object(&self)->Result<&BTreeMap<String,V>, &'static str> {
        if let V::O(v)=self {Ok(v)} else {Err("ObjectRequired")}
    }
    pub fn array(&self)->Result<&[V], &'static str> {
        if let V::A(v)=self {Ok(v)} else {Err("ArrayRequired")}
    }
    pub fn string(&self)->Result<&str, &'static str> {
        if let V::S(v)=self {Ok(v)} else {Err("StringRequired")}
    }
    pub fn uint(&self)->Result<u64, &'static str> {
        if let V::U(v)=self {Ok(*v)} else {Err("UnsignedIntegerRequired")}
    }
    pub fn get(&self,key:&str)->Result<&V, &'static str> {
        self.object()?.get(key).ok_or("MissingField")
    }
    pub fn keys(&self,expected:&[&str])->Result<(), &'static str> {
        let o=self.object()?;
        if o.len()!=expected.len() || expected.iter().any(|k|!o.contains_key(*k)) {
            Err("ExactFieldSet")
        } else {Ok(())}
    }
    pub fn encode(&self)->String {
        fn quote(x:&str)->String {
            let mut out=String::from("\"");
            for c in x.chars() {
                match c {
                    '\"'=>out.push_str("\\\""),'\\'=>out.push_str("\\\\"),
                    '\n'=>out.push_str("\\n"),'\r'=>out.push_str("\\r"),'\t'=>out.push_str("\\t"),
                    '\u{08}'=>out.push_str("\\b"),'\u{0c}'=>out.push_str("\\f"),
                    _=>{ assert!(c.is_ascii() && c>=' '); out.push(c); }
                }
            }
            out.push('\"');out
        }
        match self {
            V::Null=>"null".into(), V::Bool(x)=>x.to_string(), V::U(x)=>x.to_string(),
            V::S(x)=>quote(x),
            V::A(x)=>format!("[{}]",x.iter().map(V::encode).collect::<Vec<_>>().join(",")),
            V::O(x)=>format!("{{{}}}",x.iter().map(|(k,v)|format!("{}:{}",quote(k),v.encode())).collect::<Vec<_>>().join(","))
        }
    }
}

struct Parser<'a>{b:&'a [u8],i:usize,nodes:usize}
impl Parser<'_>{
    fn take(&mut self)->Result<u8,&'static str>{
        let c=*self.b.get(self.i).ok_or("UnexpectedEOF")?;self.i+=1;Ok(c)
    }
    fn string(&mut self)->Result<String,&'static str>{
        if self.take()?!=b'"'{return Err("StringStart");}
        let mut out=String::new();
        loop {
            let c=self.take()?;
            match c {
                b'"'=>break,
                b'\\'=>{let e=self.take()?;out.push(match e {
                    b'"'=>'"',b'\\'=>'\\',b'n'=>'\n',b'r'=>'\r',b't'=>'\t',b'b'=>'\u{08}',b'f'=>'\u{0c}',
                    _=>return Err("ASCIIStringEscape")});},
                0x20..=0x7e=>out.push(c as char),
                _=>return Err("ASCIIString")
            }
            if out.len()>8192{return Err("StringCap");}
        }
        Ok(out)
    }
    fn value(&mut self,depth:usize)->Result<V,&'static str>{
        self.nodes+=1;if depth>16||self.nodes>4096{return Err("JSONShapeCap");}
        let c=*self.b.get(self.i).ok_or("UnexpectedEOF")?;
        match c {
            b'"'=>Ok(V::S(self.string()?)),
            b'['=>{
                self.i+=1;let mut out=Vec::new();
                if self.b.get(self.i)==Some(&b']'){self.i+=1;return Ok(V::A(out));}
                loop {
                    if out.len()>=512{return Err("JSONArrayCap");}
                    out.push(self.value(depth+1)?);
                    match self.take()?{b']'=>break,b','=>{},_=>return Err("ArrayDelimiter")}
                }
                Ok(V::A(out))
            }
            b'{'=>{
                self.i+=1;let mut out=BTreeMap::new();
                if self.b.get(self.i)==Some(&b'}'){self.i+=1;return Ok(V::O(out));}
                loop {
                    if out.len()>=64{return Err("JSONObjectCap");}
                    let k=self.string()?;if self.take()?!=b':'{return Err("ObjectColon");}
                    let v=self.value(depth+1)?;if out.insert(k,v).is_some(){return Err("DuplicateKey");}
                    match self.take()?{b'}'=>break,b','=>{},_=>return Err("ObjectDelimiter")}
                }
                Ok(V::O(out))
            }
            b'0'..=b'9'=>{
                let start=self.i;while matches!(self.b.get(self.i),Some(b'0'..=b'9')){self.i+=1;}
                let text=std::str::from_utf8(&self.b[start..self.i]).map_err(|_|"ASCII")?;
                let n=text.parse::<u64>().map_err(|_|"U64Range")?;
                if n.to_string()!=text{return Err("CanonicalInteger");}Ok(V::U(n))
            }
            _=>{
                for (word,v) in [(b"true".as_slice(),V::Bool(true)),(b"false".as_slice(),V::Bool(false)),(b"null".as_slice(),V::Null)] {
                    if self.b[self.i..].starts_with(word){self.i+=word.len();return Ok(v);}
                }
                Err("JSONToken")
            }
        }
    }
}
pub fn parse(raw:&[u8])->Result<V,&'static str>{
    if raw.is_empty()||raw.len()>32767||!raw.is_ascii(){return Err("BoundedASCIIJSON");}
    let mut p=Parser{b:raw,i:0,nodes:0};let value=p.value(0)?;
    if p.i!=raw.len()||value.encode().as_bytes()!=raw{return Err("CanonicalJSONRequired");}
    Ok(value)
}
