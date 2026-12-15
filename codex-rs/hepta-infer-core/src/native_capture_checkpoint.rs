//! Retain each capture's actual physical cut across native checkpoint replacement.
//! A later usage refinement may fence the public exact-current read; compaction
//! must still retain that original attempt and cannot permit a second capture.
use super::*;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct CaptureCheckpoint {
    physical: NativeRunRecord,
    record: NativeCaptureRecordV1,
}

#[derive(Serialize)]
struct CaptureCheckpointRef<'a> {
    physical: &'a NativeRunRecord,
    record: &'a NativeCaptureRecordV1,
}

impl NativeCaptureJournal {
    pub(in crate::durable_control) fn append_checkpoint_lines(
        &self,
        image: &mut Vec<u8>,
        native: &super::super::native::NativeJournal,
    ) -> Result<(), Error> {
        if self.records.len() != self.physical.len() {
            return Err(Error::CorruptJournal("capture checkpoint physical set"));
        }
        for (id, record) in &self.records {
            let physical = self
                .physical
                .get(id)
                .ok_or(Error::CorruptJournal("capture checkpoint physical record"))?;
            native.validate_captured_record(physical)?;
            validate_checkpoint_record(physical, record)?;
            let json = serde_json::to_string(&CaptureCheckpointRef { physical, record })
                .map_err(|_| Error::CorruptJournal("capture checkpoint encode"))?;
            super::super::push_image_line(image, CHECKPOINT_PREFIX, &json)?;
        }
        Ok(())
    }

    pub(in crate::durable_control) fn replay_checkpoint(
        &mut self,
        json: &str,
        native: &super::super::native::NativeJournal,
    ) -> Result<(), Error> {
        let checkpoint: CaptureCheckpoint = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("capture checkpoint decode"))?;
        native.validate_captured_record(&checkpoint.physical)?;
        validate_checkpoint_record(&checkpoint.physical, &checkpoint.record)?;
        let id = checkpoint.record.request.native_request_id.clone();
        if self.records.contains_key(&id) || self.physical.contains_key(&id) {
            return Err(Error::CorruptJournal("duplicate capture checkpoint"));
        }
        self.physical.insert(id.clone(), checkpoint.physical);
        self.records.insert(id, checkpoint.record);
        Ok(())
    }
}

fn validate_checkpoint_record(
    physical: &NativeRunRecord,
    record: &NativeCaptureRecordV1,
) -> Result<(), Error> {
    let native = BTreeMap::from([(physical.request.request_id.clone(), physical.clone())]);
    let mut replayed = NativeCaptureJournal::default();
    replayed.apply(
        Event::Begin {
            request: record.request.clone(),
        },
        &native,
    )?;
    if let Some(response) = &record.response {
        replayed.apply(
            Event::Response {
                native_request_id: record.request.native_request_id.clone(),
                attempt_id: record.request.attempt_id.clone(),
                request_digest: record.request.request_digest.clone(),
                response: response.clone(),
            },
            &native,
        )?;
    }
    if replayed.records.get(&record.request.native_request_id) != Some(record)
        || replayed.physical.get(&physical.request.request_id) != Some(physical)
        || replayed.records.len() != 1
    {
        return Err(Error::CorruptJournal("capture checkpoint state"));
    }
    Ok(())
}
