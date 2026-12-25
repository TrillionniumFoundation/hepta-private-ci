use std::error::Error;
use std::io::{self, Read};
use std::str::FromStr;
use codex_hepta_types::{Digest32, StableId};

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;
pub const NATIVE_COMMIT: &str = "ca4bf923d0be4ce3679f4a067134b1d0a81513c3";

pub fn ensure(condition: bool, code: &str) -> Result<()> {
    if condition { Ok(()) } else { Err(io::Error::other(code).into()) }
}

pub struct Reader { words: std::vec::IntoIter<String> }
impl Reader {
    pub fn stdin(header: &str) -> Result<Self> {
        let mut bytes = Vec::new();
        io::stdin().lock().take(131073).read_to_end(&mut bytes)?;
        ensure(bytes.len() <= 131072, "INPUT_BYTE_LIMIT")?;
        let text = String::from_utf8(bytes)?;
        ensure(text.is_ascii(), "ASCII_WIRE_REQUIRED")?;
        let mut reader = Self {
            words: text.split_ascii_whitespace().map(str::to_owned).collect::<Vec<_>>().into_iter(),
        };
        reader.expect(header)?;
        reader.expect(NATIVE_COMMIT)?;
        Ok(reader)
    }
    pub fn take(&mut self) -> Result<String> {
        self.words.next().ok_or_else(|| io::Error::other("TRUNCATED_WIRE").into())
    }
    pub fn expect(&mut self, expected: &str) -> Result<()> {
        ensure(self.take()? == expected, "WIRE_TAG_MISMATCH")
    }
    pub fn number<T: FromStr>(&mut self) -> Result<T> where T::Err: Error + 'static {
        Ok(self.take()?.parse()?)
    }
    pub fn id(&mut self) -> Result<StableId> { Ok(StableId::new(self.take()?)?) }
    pub fn digest(&mut self) -> Result<Digest32> { self.number() }
    pub fn word(&mut self) -> Result<u64> {
        let text = self.take()?;
        ensure(text.len() == 16 && text.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
               "F64_HEX_WORD")?;
        Ok(u64::from_str_radix(&text, 16)?)
    }
    pub fn end(&mut self) -> Result<()> { ensure(self.words.next().is_none(), "TRAILING_WIRE") }
    pub fn digests4(&mut self) -> Result<[Digest32; 4]> {
        let mut out = [Digest32::ZERO; 4];
        for item in &mut out { *item = self.digest()?; }
        Ok(out)
    }
    pub fn u64s4(&mut self) -> Result<[u64; 4]> {
        let mut out = [0; 4];
        for item in &mut out { *item = self.number()?; }
        Ok(out)
    }
    pub fn u16s4(&mut self) -> Result<[u16; 4]> {
        let mut out = [0; 4];
        for item in &mut out { *item = self.number()?; }
        Ok(out)
    }
}

pub fn main_result(result: Result<()>) {
    if let Err(error) = result {
        eprintln!("READBACK_ERROR\t{error}");
        std::process::exit(1);
    }
}
