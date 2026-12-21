use std::error::Error;
use std::future::pending;
use std::io;
use std::time::Duration;

#[path = "../examples/hmi_jsonl_support/closeout.rs"]
mod closeout;

use closeout::WriterResult;
use closeout::finish_writer;

#[tokio::test]
async fn completed_writer_closes_successfully() -> Result<(), Box<dyn Error>> {
    let writer = tokio::spawn(async { Ok(()) });
    finish_writer(writer).await
}

#[tokio::test]
async fn writer_io_error_is_preserved() -> Result<(), Box<dyn Error>> {
    let writer = tokio::spawn(async {
        Err::<(), Box<dyn Error + Send + Sync>>(
            io::Error::new(io::ErrorKind::BrokenPipe, "writer output closed").into(),
        )
    });
    let Err(error) = finish_writer(writer).await else {
        return Err("writer failure was reported as success".into());
    };
    let Some(error) = error.downcast_ref::<io::Error>() else {
        return Err("the original writer error type was lost".into());
    };
    assert!(error.kind() == io::ErrorKind::BrokenPipe);
    assert!(error.to_string() == "writer output closed");
    Ok(())
}

#[tokio::test]
async fn writer_join_error_is_preserved() -> Result<(), Box<dyn Error>> {
    let writer = tokio::spawn(pending::<WriterResult>());
    writer.abort();
    let Err(error) = finish_writer(writer).await else {
        return Err("cancelled writer task was reported as success".into());
    };
    let Some(error) = error.downcast_ref::<tokio::task::JoinError>() else {
        return Err("the original writer join error type was lost".into());
    };
    assert!(error.is_cancelled());
    Ok(())
}

#[tokio::test]
async fn pending_writer_closeout_reports_timeout() -> Result<(), Box<dyn Error>> {
    let writer = tokio::spawn(pending::<WriterResult>());
    let outcome =
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), finish_writer(writer)).await?;
    let Err(error) = outcome else {
        return Err("writer closeout timeout was reported as success".into());
    };
    let Some(error) = error.downcast_ref::<io::Error>() else {
        return Err("writer timeout did not retain its typed failure".into());
    };
    assert!(error.kind() == io::ErrorKind::TimedOut);
    assert!(error.to_string().contains("abort requested"));
    Ok(())
}
