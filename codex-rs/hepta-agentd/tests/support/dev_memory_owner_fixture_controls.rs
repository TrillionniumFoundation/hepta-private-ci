// Explicit privileged control operations, included only by their actual consumer.
impl OwnerFixture {
    pub(crate) async fn start_incomplete_request(&self) -> anyhow::Result<tokio::net::UnixStream> {
        let mut stream = tokio::net::UnixStream::connect(&self.config.socket).await?;
        anyhow::ensure!(
            stream.peer_cred()?.uid() == self.config.owner_uid,
            "dev owner server peer UID differs"
        );
        stream.write_u32(1).await?;
        Ok(stream)
    }

    pub(crate) fn revoke(&mut self, head: Head) -> anyhow::Result<Head> {
        let request = self.request(Some(head), Action::Revoke)?;
        let mut frame = serde_json::to_vec(&json!({"action":"revoke","request":&request}))?;
        frame.push(b'\n');
        let input = self.input.as_mut().context("fixture input closed")?;
        input.write_all(&frame)?;
        input.flush()?;
        let response = line(&mut self.output)?;
        self.verify(
            &request,
            serde_json::from_value(response["reply"].clone())?,
            /*uid*/ 0,
        )
    }
}
