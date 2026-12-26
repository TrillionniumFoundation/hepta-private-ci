pub mod collection;
pub mod item;
pub mod prompt;
pub mod service;

use serde::Deserialize;
use serde::Serialize;
use zbus::OwnedObjectPath;
use zbus::Type;
use zeroize::Zeroize;
use zeroize::ZeroizeOnDrop;

#[derive(Debug, Serialize, Deserialize, Type, Zeroize, ZeroizeOnDrop)]
pub struct SecretStruct {
    #[zeroize(skip)]
    pub(crate) session: OwnedObjectPath,
    pub(crate) parameters: Vec<u8>,
    pub(crate) value: Vec<u8>,
    pub(crate) content_type: String,
}
