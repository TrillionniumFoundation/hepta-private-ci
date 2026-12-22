//! This harness includes the complete, byte-verified original production file.
//! Every domain result comes from that original implementation and real crate types.
use codex_exec_server::ExecServerError;
use std::io::Read;
use std::io::Write;

mod original {
    include!(env!("HEPTA_NOISE_FRAMING_ORIGINAL_SOURCE"));

    pub(super) fn prefix(length: usize) -> Result<Vec<Vec<u8>>, crate::ExecServerError> {
        message_length_prefix(length).map(|bytes| vec![bytes.to_vec()])
    }

    pub(super) fn push_original(
        initial: &[u8],
        record: &[u8],
    ) -> (Result<Vec<Vec<u8>>, crate::ExecServerError>, Vec<u8>) {
        let mut decoder = MessageDecoder {
            buffered: bytes::BytesMut::from(initial),
        };
        let result = decoder.push(record).map(|messages| {
            messages
                .into_iter()
                .map(|message| message.to_vec())
                .collect()
        });
        (result, decoder.buffered.to_vec())
    }

    pub(super) fn frame(payload: &[u8]) -> Result<Vec<Vec<u8>>, crate::ExecServerError> {
        frame_message(payload).map(|bytes| vec![bytes])
    }
}

fn read_word(input: &mut impl Read) -> std::io::Result<u64> {
    let mut bytes = [0_u8; 8];
    input.read_exact(&mut bytes)?;
    Ok(u64::from_le_bytes(bytes))
}

fn read_bytes(input: &mut impl Read) -> std::io::Result<Vec<u8>> {
    let size = read_word(input)?;
    let size = usize::try_from(size).map_err(std::io::Error::other)?;
    if size > 67_170_308 {
        return Err(std::io::Error::other(
            "oracle fixture exceeds frozen maximum",
        ));
    }
    let mut bytes = vec![0_u8; size];
    input.read_exact(&mut bytes)?;
    Ok(bytes)
}

fn write_word(output: &mut impl Write, value: u64) -> std::io::Result<()> {
    output.write_all(&value.to_le_bytes())
}

fn write_bytes(output: &mut impl Write, bytes: &[u8]) -> std::io::Result<()> {
    write_word(output, bytes.len() as u64)?;
    output.write_all(bytes)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = std::io::stdin().lock();
    let mut output = std::io::BufWriter::new(std::io::stdout().lock());
    let count = read_word(&mut input)?;
    for index in 0..count {
        let operation = read_word(&mut input)?;
        let (result, remaining) = match operation {
            0 => (
                original::prefix(usize::try_from(read_word(&mut input)?)?),
                Vec::new(),
            ),
            1 => {
                let initial = read_bytes(&mut input)?;
                let record = read_bytes(&mut input)?;
                original::push_original(&initial, &record)
            }
            2 => (original::frame(&read_bytes(&mut input)?), Vec::new()),
            other => return Err(format!("unknown oracle operation {other}").into()),
        };
        let (status, error, messages) = match result {
            Ok(messages) => (0, String::new(), messages),
            Err(ExecServerError::Protocol(message)) => (1, message, Vec::new()),
            Err(other) => (2, other.to_string(), Vec::new()),
        };
        write_word(&mut output, index)?;
        write_word(&mut output, status)?;
        write_bytes(&mut output, error.as_bytes())?;
        write_word(&mut output, messages.len() as u64)?;
        for message in messages {
            write_bytes(&mut output, &message)?;
        }
        write_bytes(&mut output, &remaining)?;
    }
    let mut tail = [0_u8; 1];
    if input.read(&mut tail)? != 0 {
        return Err("oracle input contains a suffix".into());
    }
    output.flush()?;
    Ok(())
}
