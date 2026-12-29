    let old_head=Digest32::from_array(@head_bytes@);
    let parent=native_config(old_head,Generation::new(1)?);
    let parent_weights=Digest32::from_array(@weights_bytes@);
    let first_identity=Digest32::of_parts(&[b"hcsn-snapshot-v1",parent_weights.as_array(),
            parent.digest()?.as_array(),code.as_array(),subject_hash().as_array(),
            objective().as_array(),&1u64.to_le_bytes()]);
    let identity=if generation==1 {identity} else {
        Digest32::of_parts(&[b"hcsn-bridge-denoland/deno-254549617-v1",
            first_identity.as_array(),identity.as_array(),a[7].as_bytes(),b"@first_journal@"])
    };
