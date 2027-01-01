use std::io;

use tokio::io::AsyncRead;
use tokio::io::AsyncReadExt;

// Match the former Tokio BufReader's 8 KiB working buffer, not a stderr payload cap.
// Two lookahead bytes distinguish an exact-size line followed by CRLF from a long line.
const FRAGMENT_BYTES: usize = 8 * 1024;

#[derive(Debug, PartialEq, Eq)]
pub(super) struct StderrFragment {
    pub(super) text: String,
    pub(super) line_complete: bool,
}

/// Drains arbitrarily long diagnostics without retaining an entire unterminated line.
/// Reader-added storage is fixed; each returned diagnostic string is at most 8 KiB.
pub(super) struct StdioStderrReader<R> {
    reader: R,
    buffer: [u8; FRAGMENT_BYTES + 2],
    len: usize,
    eof: bool,
}

impl<R: AsyncRead + Unpin> StdioStderrReader<R> {
    pub(super) fn new(reader: R) -> Self {
        Self {
            reader,
            buffer: [0; FRAGMENT_BYTES + 2],
            len: 0,
            eof: false,
        }
    }

    pub(super) async fn next_fragment(&mut self) -> io::Result<Option<StderrFragment>> {
        loop {
            if self.eof && self.len == 0 {
                return Ok(None);
            }
            let newline = self.buffer[..self.len].iter().position(|byte| *byte == b'\n');
            let line_end = newline.unwrap_or(self.len);
            let text_end = if newline.is_some()
                && line_end > 0
                && self.buffer[line_end - 1] == b'\r'
            {
                line_end - 1
            } else {
                line_end
            };
            let line_complete = (newline.is_some() || self.eof) && text_end <= FRAGMENT_BYTES;
            if line_complete || self.eof || self.len == self.buffer.len() || newline.is_some() {
                let end = if line_complete {
                    text_end
                } else {
                    FRAGMENT_BYTES
                };
                let text = match std::str::from_utf8(&self.buffer[..end]) {
                    Ok(text) => text,
                    Err(error) if !line_complete && error.error_len().is_none() => {
                        // Carry the incomplete scalar into the next read instead of replacing it.
                        std::str::from_utf8(&self.buffer[..error.valid_up_to()]).map_err(|_| {
                            io::Error::new(
                                io::ErrorKind::InvalidData,
                                "stream did not contain valid UTF-8",
                            )
                        })?
                    }
                    Err(_) => {
                        return Err(io::Error::new(
                            io::ErrorKind::InvalidData,
                            "stream did not contain valid UTF-8",
                        ));
                    }
                }
                .to_owned();
                let consumed = if line_complete {
                    line_end + usize::from(newline.is_some())
                } else {
                    text.len()
                };
                self.buffer.copy_within(consumed..self.len, /*dest*/ 0);
                self.len -= consumed;
                return Ok(Some(StderrFragment {
                    text,
                    line_complete,
                }));
            }

            let read = self.reader.read(&mut self.buffer[self.len..]).await?;
            self.len += read;
            self.eof = read == 0;
        }
    }
}

#[cfg(test)]
#[path = "client_transport_stderr_tests.rs"]
mod tests;
