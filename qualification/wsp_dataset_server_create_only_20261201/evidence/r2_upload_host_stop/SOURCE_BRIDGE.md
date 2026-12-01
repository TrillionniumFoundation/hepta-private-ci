# R2 upload admission stop

R2 is a completed failed process, with one acknowledged StartBlobUpload and no HTTP PUT or CreateDataset request. The fixed continuation slot is spent. No source version may refresh it.

The original immutable transport is `TrillionniumFoundation/hepta-private-ci@87fc7a7e7370e8cbfb78880dfab5badfdbbe87ce/qualification/wsp_kaggle_private_dataset_20261130/dataset_transport.py` (9,349 bytes; SHA-256 `66c515b1453ec4df1cd15ee07e19bcf432ba2cf42f95b19c5c15d5ebeba8931a`). Its first executable statement in `put_blob` invokes the inherited download URL validator. Opener construction, local file access and HTTP Request construction occur only after that guard. The pinned `kaggle_transport.py` (23,691 bytes; `99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c`) rejects this acknowledged host with the observed error. The PUT dispatch event is an intent, not proof that an HTTP request was sent.

The complete original ACK is 473 bytes with SHA-256 `4c909905128621cae39bc377c5ec3fae4c40895a049f667f260860b28bb74712`. Its HTTPS host is `www.googleapis.com`; the full URL and token remain private. Its upload path has the Cloud Storage JSON API shape and its query identifies a resumable upload. This document does not grant upload authority or modify the retained failure.

## Primary source contract

[Kaggle's uploader](https://github.com/Kaggle/kagglehub/blob/03c1f544fb5e87019f5d77e4fc129455aa573278/src/kagglehub/gcs_upload.py), Git blob `c38f7c408429ff2be746b14ec770db00923b6f40`, is 12,007 bytes with SHA-256 `1014a99c2c3527d267a1371ef3931aaed0d938ff0c80c0675913597ea109af55`. It takes the service's returned create URL as the upload session URI and uses a separate PUT request. For a nonempty file its first range spans the entire file. This source's retry and fallback-token behavior are not inherited by our once-only design.

[Google Cloud's endpoint specification](https://docs.cloud.google.com/storage/docs/request-endpoints) identifies `www.googleapis.com` as a supported JSON API endpoint, while recommending `storage.googleapis.com`. [Its resumable upload protocol](https://docs.cloud.google.com/storage/docs/performing-resumable-uploads) defines a single whole-file PUT to the returned session URI, with the full content length, and a complete 200/201 response. The session URI is a private bearer capability. These are source and protocol facts; no PUT success is claimed here.

A future separately reviewed upload-specific path must preserve the original download allowlist, exact ACK/session/file binding, credential isolation, no redirects, no automatic retry and cumulative six-start/six-PUT/one-Create ceiling. It must consume a fixed child claim inside the already spent slot and retain all earlier events unchanged.
