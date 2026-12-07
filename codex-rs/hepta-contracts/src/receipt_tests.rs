use pretty_assertions::assert_eq;
use sha2::Digest;
use sha2::Sha256;
use sha2::Sha512;

use super::Sha256Digest;

#[test]
fn digest_backends_preserve_reference_bytes_across_padding_and_block_boundaries() {
    // Reference values use OpenSSL-backed Python hashlib, independently of
    // RustCrypto. Both families are covered because sha2/asm also affects SHA-512.
    let vectors: &[(usize, &str, &str)] = &[
        (
            0,
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e",
        ),
        (
            3,
            "b39fad1a1075f64570b3226d339ea818f9c66ecd2f1c59fd8b9c5a32b54c513f",
            "b634899da10b86dd03ad5e7cef4279fa2addbc82a4fdc782c99d95d776ceec8777201d4acdf259e9f935fa43ff71ac7e7317220734b9f43bd9192c8bdf46ac8c",
        ),
        (
            55,
            "2900465fcb533e05a158fd2b3be0e5e3b03740d83060aa3580e0d98a96bf2384",
            "2fd061a12ae849786141611e02a18ad9dad5d1cf6980f67fd4021fe369e4fef874548e9e5146e53622a919b3dcbd652f9abdd9578c4bd0c8e28d38008ea922b5",
        ),
        (
            56,
            "31454ff48ef36af2f08fd511bdc37d9d5855ac23e992e5ff5445cb6b7674a674",
            "78ade6b0c755effd2b093d02bbeb8354d57c3e0c36457f941b47e2b384bc0a279c4cdaae1f9968e47bfa1e94438c33af1253067677087890f35f944a6fb8693e",
        ),
        (
            63,
            "5f6401b96532c36de4e65beec0409b69b1d181864c8009b7a04f43e5d56350d1",
            "853d2f48b4e8c74aa7c547ad831787b4f2bb85aa2851241a7fd1a38f651c2eb5816990092a4cd336d86dba73f0191f69a8825c7f5f2991bdcc2fb9661af22f46",
        ),
        (
            64,
            "94eb5de4943613fd048dc93393ab06877405faa39c11f53e9386083339833e7e",
            "be7cccdacc7551d40828f4f3568f741a224ec5e5274ca547e06ad5dc8313456706033259aa46937a061bc30f9913597e0b591c6492da5334e9148bbb91ce805b",
        ),
        (
            65,
            "fc518669b6eb4b4dd91827ecacef86689c725bd5bab888fd3b26dbb196eec954",
            "3be887ac920f6d448401e32d90815cbff19ec9b8042d9e14bd5d289db18437736f1a00b7573607684d83dc2f398ee82f5296beae0231e5bd2fe139b20292a18c",
        ),
        (
            111,
            "aeca4f5a02aead30b044df2ce00b97f2f4874c25352eaa1916a1831819dcc3dd",
            "4d1db900250c96436052fbca79c13acbf378aad9c35b87d94c3803264df61fd22cbd327c8938d024db372abf4208934ee09367d571d6c670bf74ee07b83e7506",
        ),
        (
            112,
            "cec7a189fcea0a38f025f11208b1bd2b12ec291ff00ec5448a325c5c8db0c7ac",
            "dfb715ca3478a894302ace39c42d1d6646e1044f2247a6274d8b42d155d2fdbe7017195e85cfba96bedc51f84c44638978a540039ff09c64cef6c0c5ccc8f7b6",
        ),
        (
            113,
            "cf1a963953155c44d16895e04631102a3e8c239321e045b9a62d71eac1c4a67a",
            "604b00570a65f49111782330fd36bef680bcc58e13288cbec1b8554e81de17b05f53e1293d33673872d0d48a57aba35f539643a3b8210d2bef35531f2b441451",
        ),
        (
            127,
            "0fe729ff19257bd6fec853acc2ea355f6b34b58e6c0f684c3e188fcdfcd9baae",
            "f93a0e7465b294188e8aa2b1cc2e98bc8d5115d46f51c7a9ec599b9d9f96a80fef6a4f226b648c89bd9eac23b3d64264898b568d915c66666c44cd0319e2ef56",
        ),
        (
            128,
            "0aedd4856f8eba0963627336ad5144a9a7dbe12498e6066f0165fc97d8ddee4c",
            "0b4815d35f9d07b1a30de2790e1be2a720234295cd7b4d9e9af51719ff90019f1fe6d4e402a7dcc4177085023dc460ab743dad9b2c1dda42662bda5d3b2e155b",
        ),
        (
            129,
            "4f1757ae4bffbae86d775b831765b75af154d52f7deaa46dd378051a2d3ad57f",
            "1809db04d02717483e04bc4333a14308bd2d0213ba7bf2c63f11eb1b8a0af8252e67fd104fd466fb95f945539824d8e4183155fa5ced0bee3dad46d9384a0bd5",
        ),
        (
            10_000,
            "fd5bacc87777cccb482e36adf750a5ada25fcd22b6516c053868a1f8399c435e",
            "4f2c5a2418d85b592d7202ab5036e1d77967cf5a3795922de46c2bea0f399c1ede8690c6998ccb02872364c53ce8bacdd9809fb6cc07493b102ae05e32d607b1",
        ),
    ];
    for &(length, expected_sha256, expected_sha512) in vectors {
        let payload = (0..length)
            .map(|index| ((index * 37 + 11) % 256) as u8)
            .collect::<Vec<_>>();
        assert_eq!(Sha256Digest::for_bytes(&payload).as_str(), expected_sha256);
        let mut streamed = Sha256::new();
        for chunk in payload.chunks(/*chunk_size*/ 17) {
            streamed.update(chunk);
        }
        assert_eq!(
            Sha256Digest::from_sha256_output(streamed.finalize()).as_str(),
            expected_sha256
        );
        assert_eq!(format!("{:x}", Sha512::digest(&payload)), expected_sha512);
    }
}
