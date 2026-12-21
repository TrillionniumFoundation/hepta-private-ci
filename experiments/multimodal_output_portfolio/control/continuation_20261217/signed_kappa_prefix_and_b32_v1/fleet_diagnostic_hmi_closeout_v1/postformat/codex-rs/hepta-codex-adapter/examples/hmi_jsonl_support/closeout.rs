use std::error::Error;
use std::io;
use std::time::Duration;

use tokio::task::JoinHandle;

pub(crate) type WriterResult = Result<(), Box<dyn Error + Send + Sync>>;

/// Observes the writer for one second; timeout requests abort, not proven exit.
pub(crate) async fn finish_writer(
    mut writer: JoinHandle<WriterResult>,
) -> Result<(), Box<dyn Error>> {
    match tokio::time::timeout(Duration::from_secs(/*secs*/ 1), &mut writer).await {
        Ok(Ok(Ok(()))) => Ok(()),
        Ok(Ok(Err(error))) => Err(error),
        Ok(Err(error)) => Err(error.into()),
        Err(elapsed) => {
            writer.abort();
            Err(io::Error::new(
                io::ErrorKind::TimedOut,
                format!("output writer closeout timed out; abort requested: {elapsed}"),
            )
            .into())
        }
    }
}
