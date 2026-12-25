// Copyright 2022 The Matrix.org Foundation C.I.C.
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

use base64::Engine as _;
use matrix_sdk_store_encryption::StoreCipher;
use tokio::sync::Semaphore;
use vodozemac::base64_encode;
use zeroize::Zeroize;

use crate::OpenStoreError;
use crate::Secret;

// Shared across all SQLite store types and clients in the process.
static CIPHER_WORKERS: Semaphore = Semaphore::const_new(/*permits*/ 4);

/// Prepare a store cipher without holding a database connection.
///
/// Waiting for capacity is cancellable. Once spawned, the worker retains its
/// permit until it exits, even if its async owner is cancelled. The optional
/// export is persisted only by the async owner after this computation returns.
pub(crate) async fn prepare_store_cipher(
    secret: Secret,
    encrypted_cipher: Option<Vec<u8>>,
) -> Result<(StoreCipher, Option<Vec<u8>>), OpenStoreError> {
    let permit = CIPHER_WORKERS
        .acquire()
        .await
        .map_err(OpenStoreError::InitCipherPermit)?;
    tokio::task::spawn_blocking(move || {
        let _permit = permit;
        compute_store_cipher(secret, encrypted_cipher)
    })
    .await
    .map_err(OpenStoreError::InitCipherTask)?
    .map_err(OpenStoreError::InitCipher)
}

/// Compute a cipher and optional encrypted export without database access.
/// Owned secrets and cipher keys retain their existing zeroizing drops.
fn compute_store_cipher(
    secret: Secret,
    encrypted_cipher: Option<Vec<u8>>,
) -> Result<(StoreCipher, Option<Vec<u8>>), matrix_sdk_store_encryption::Error> {
    let mut export_to_save = None;
    let cipher = if let Some(encrypted) = encrypted_cipher {
        match &secret {
            Secret::PassPhrase(passphrase) => StoreCipher::import(passphrase, &encrypted)?,
            Secret::Key(key) => StoreCipher::import_with_key(key.as_slice(), &encrypted)?,
            Secret::HighEntropyPassPhrase {
                key,
                base64_variant,
            } => {
                // Element X apps used the passphrase-based secret variant even though the
                // underlying secret was a randomly generated key.
                //
                // The `HighEntropyPassPhrase` variant was introduced to migrate these cipher
                // exports from a passphrase-based setup to a key-based setup.
                //
                // We first attempt to decrypt the cipher using the provided high-entropy
                // passphrase as a key. If this results in a KDF mismatch, it indicates that
                // the export was originally encrypted with the high-entropy passphrase being
                // used as a passphrase instead.
                //
                // In that case, we re-encrypt the cipher using the key-based setup. On the next
                // import attempt, `import_with_key()` can then decrypt it successfully.
                match StoreCipher::import_with_key(key.as_slice(), &encrypted) {
                    Ok(cipher) => cipher,
                    Err(matrix_sdk_store_encryption::Error::KdfMismatch) => {
                        // EX generated a byte array for a key but converted it into a string by
                        // base64 encoding it to use it as a passphrase. So let's do that as
                        // well.
                        //
                        // Funnily enough, iOS used padded base64, while Android used unpadded.
                        let mut base64_passphrase = match base64_variant {
                            crate::Base64Variant::Unpadded => base64_encode(key),
                            crate::Base64Variant::Padded => {
                                base64::prelude::BASE64_STANDARD.encode(key)
                            }
                        };

                        let cipher = StoreCipher::import(&base64_passphrase, &encrypted);
                        base64_passphrase.zeroize();

                        let cipher = cipher?;
                        let export = cipher.export_with_key(key.as_slice())?;

                        export_to_save = Some(export);

                        cipher
                    }
                    Err(e) => return Err(e),
                }
            }
        }
    } else {
        let cipher = StoreCipher::new()?;

        let export = match &secret {
            Secret::PassPhrase(passphrase) => {
                #[cfg(not(test))]
                {
                    cipher.export(passphrase)
                }
                #[cfg(test)]
                {
                    cipher._insecure_export_fast_for_testing(passphrase)
                }
            }
            Secret::Key(key) => cipher.export_with_key(key.as_slice()),
            Secret::HighEntropyPassPhrase { key, .. } => cipher.export_with_key(key.as_slice()),
        }?;

        export_to_save = Some(export);

        cipher
    };

    Ok((cipher, export_to_save))
}
