// Public integer classifier probe. No task labels, account state or model credentials.
#[path = "b04_population.rs"]
mod population;

use std::io::Read;
use std::io::Write;
use std::process::Command;
use std::process::Stdio;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use core_test_support::responses;
use sha2::Digest;

use super::TestResult;

const BASE: &str = "cbddbf5b3b2f6185975c9fcdf7225c4e52122f61fe394f704e2664a13226a141";
const FIT: &str = "855e9e53172f943af065718ad2b9ad7288c2cc6514ef7a1c99bfb5a1d8fd3fdc";
const VECTOR: &str = "389f48a4aba122a3e78fcfd9438ce33b1cddcb1c6f8edc4b27e6066bdb5cbd02";
const SUCCESSOR: &str = "aeed474ba16cb7327682c82847c884b314e8e07f888be77f8956fd90e915034d";
const SUCCESSOR_HEX: &str = concat!(
    "ff0000000000000000000000000000ff0000000000fd00000000000000000000000000000000ff0000000000",
    "00000000000000fe00000000000000000000000000000000000000000400000001000100000000000000ff00",
    "0000fe0000000000000000ff0000000000000000000000000000000000000000000000000000ff0000000000",
    "0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
    "0000ff000000ff00000000000000000000000000000000000002000000000000000000000000000000000000",
    "0000000000000000000100000000000000000000000000000002ff0000ff00000000000008",
);
const PREFIX: &str = " [public-route-v1=";
const N: usize = 257;
const BYTES: usize = 2 * 3 * N;

// The external option is only enabled by the dedicated integration case.
// It never accepts a command, a variable filename, a label or a target class.
const RECOVERED: &str = "72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe";

#[derive(Clone)]
pub(super) struct Recovered {
    root: std::path::PathBuf,
    native: Option<std::sync::Arc<population::Native>>,
    pub recover: bool,
    snapshot: Option<std::sync::Arc<population::DispatchCopy>>,
    replies: std::sync::Arc<std::sync::Mutex<Vec<&'static str>>>,
}

impl Recovered {
    pub fn open() -> TestResult<Self> {
        let root = std::path::PathBuf::from(
            std::env::var_os("HEPTA_B04_WEIGHT_ROOT").ok_or("missing public distribution")?,
        );
        assert!(root.is_absolute() && root.ends_with("step18-weight"));
        assert!(root.is_dir() && root.canonicalize()? == root);
        Ok(Self {
            root,
            native: None,
            recover: false,
            snapshot: None,
            replies: std::sync::Arc::new(std::sync::Mutex::new(Vec::new())),
        })
    }

    pub fn with_native() -> TestResult<Self> {
        let mut value = Self::open()?;
        value.native = Some(std::sync::Arc::new(population::Native::new(false)?));
        Ok(value)
    }

    pub fn with_group() -> TestResult<Self> {
        let mut value = Self::open()?;
        value.native = Some(std::sync::Arc::new(population::Native::new(true)?));
        Ok(value)
    }

    pub fn with_recovery() -> TestResult<Self> {
        let mut value = Self::with_group()?;
        value.recover = true;
        Ok(value)
    }

    pub fn with_snapshot() -> TestResult<Self> {
        let mut value = Self::with_recovery()?;
        value.snapshot = Some(std::sync::Arc::new(population::DispatchCopy::default()));
        Ok(value)
    }

    pub fn arm_dispatch(&self, journal: &std::path::Path) -> TestResult<()> {
        if let Some(copy) = &self.snapshot {
            copy.arm(journal)?;
        }
        Ok(())
    }

    pub fn dispatch_copy(&self) -> TestResult<Option<&[u8]>> {
        self.snapshot.as_ref().map(|copy| copy.bytes()).transpose()
    }

    pub fn terminal_checkpoint(&self) -> TestResult<String> {
        assert!(self.recover);
        self.native
            .as_ref()
            .ok_or("missing population")?
            .terminal_checkpoint()
    }

    pub fn grouped(&self) -> bool {
        self.native.as_ref().is_some_and(|owner| owner.grouped)
    }

    pub fn checkpoint(&self, phase: &str) -> TestResult<String> {
        self.native
            .as_ref()
            .ok_or("missing local population")?
            .checkpoint(phase)
    }

    fn read(&self, phase: &str) -> TestResult<Vec<u8>> {
        use std::os::unix::fs::MetadataExt;

        let path = self.root.join("current.i16le");
        assert!(path.canonicalize()? == path);
        let before = std::fs::symlink_metadata(&path)?;
        assert!(before.is_file() && before.len() == BYTES as u64);
        let mut file = std::fs::File::open(&path)?;
        let current = file.metadata()?;
        assert!(
            current.is_file() && current.dev() == before.dev() && current.ino() == before.ino()
        );
        let mut bytes = Vec::new();
        std::io::Read::by_ref(&mut file)
            .take((BYTES + 1) as u64)
            .read_to_end(&mut bytes)?;
        let after = file.metadata()?;
        assert_eq!(after.len(), BYTES as u64);
        assert_eq!(bytes.len(), BYTES);
        assert_eq!(digest(&bytes), RECOVERED);
        eprintln!("B04_ROUTE loaded={phase} bytes={BYTES} sha256={RECOVERED}");
        Ok(bytes)
    }

    pub fn observed(&self) -> TestResult<[&'static str; 4]> {
        let guard = self.replies.lock().map_err(|_| "public reply state")?;
        let answers: [&'static str; 4] = guard.as_slice().try_into()?;
        assert_eq!(answers[2], "observed");
        assert_eq!(answers[1], answers[3]);
        Ok(answers)
    }
}

fn digest(data: &[u8]) -> String {
    super::Digest32::from_array(sha2::Sha256::digest(data).into()).to_string()
}

fn decode(s: &str) -> Result<Vec<u8>, std::num::ParseIntError> {
    assert!(s.is_ascii() && s.len().is_multiple_of(2));
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16))
        .collect()
}

pub(super) fn append(prompt: &mut String, successor: bool) {
    prompt.push_str(PREFIX);
    prompt.push_str(if successor {
        SUCCESSOR_HEX
    } else {
        &PUBLIC[4 * BYTES..]
    });
    prompt.push(']');
}

// This executable entrypoint receives one pinned matrix and one public vector
// over stdin. Neither the prompt nor the recorded expected result is its input.
#[test]
#[ignore = "requires the public-only numerical pipe from the independent local route test"]
fn classify() -> TestResult<()> {
    assert_eq!(std::env::var("HEPTA_B04_CLASSIFY")?, "public-v1");
    let mut input = Vec::new();
    std::io::stdin()
        .lock()
        .take((BYTES + N + 1) as u64)
        .read_to_end(&mut input)?;
    assert_eq!(input.len(), BYTES + N);
    let (matrix, vector) = input.split_at(BYTES);
    assert_eq!(digest(vector), VECTOR);
    let fit = match digest(matrix).as_str() {
        BASE => false,
        FIT | RECOVERED => true,
        _ => return Err("unexpected public matrix".into()),
    };
    let mut logits = [0_i64; 3];
    for (i, &v) in vector.iter().enumerate() {
        let v = i64::from(v as i8);
        assert!((-8..=8).contains(&v));
        for (k, sum) in logits.iter_mut().enumerate() {
            let offset = 2 * if fit { 3 * i + k } else { N * k + i };
            let w = i16::from_le_bytes([matrix[offset], matrix[offset + 1]]);
            *sum += v * i64::from(w);
        }
    }
    eprintln!("B04_PUBLIC {}", serde_json::to_string(&logits)?);
    Ok(())
}

fn invoke(case: &str, matrix: &[u8], vector: &[u8]) -> TestResult<&'static str> {
    assert_eq!(vector.len(), N);
    assert_eq!(digest(vector), VECTOR);
    assert_eq!(matrix.len(), BYTES);
    let role = match digest(matrix).as_str() {
        BASE => "parent",
        FIT => "candidate",
        RECOVERED => "recovered",
        _ => return Err("matrix outside fixture".into()),
    };
    let temp = tempfile::tempdir()?;
    let mut child = Command::new(std::env::current_exe()?)
        .current_dir(temp.path())
        .env_clear()
        .env("HEPTA_B04_CLASSIFY", "public-v1")
        .args(["--ignored", "--exact", "route::classify", "--nocapture"])
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()?;
    assert_ne!(child.id(), std::process::id());
    let mut stdin = child.stdin.take().ok_or("missing numerical input")?;
    let sent = stdin
        .write_all(matrix)
        .and_then(|()| stdin.write_all(vector));
    drop(stdin);
    let result = child.wait_with_output()?;
    sent?;
    assert!(result.status.success(), "classifier did not complete");
    let stderr = std::str::from_utf8(&result.stderr)?;
    let mut outputs = stderr.lines().filter_map(|s| s.strip_prefix("B04_PUBLIC "));
    let scores: [i64; 3] = serde_json::from_str(outputs.next().ok_or("no public scores")?)?;
    assert!(outputs.next().is_none());
    let mut best = 0;
    for k in 1..3 {
        if scores[k] > scores[best] {
            best = k;
        }
    }
    let answer = ["M00", "M04", "M10"][best];
    eprintln!(
        "B04_ROUTE case={case} role={role} scores={},{},{} class={answer}",
        scores[0], scores[1], scores[2]
    );
    Ok(answer)
}

fn stream(
    index: usize,
    request: &responses::ResponsesRequest,
    recovered: Option<&Recovered>,
) -> TestResult<String> {
    let inputs = request.message_input_texts("user");
    let mut values = inputs.iter().flat_map(|s| s.split(PREFIX).skip(1));
    let id = [
        super::FIRST,
        super::NEXT,
        "b04-independent",
        super::reopen::RENEWED,
    ][index];
    let answer = if index == 2 {
        assert!(values.next().is_none());
        assert!(
            inputs
                .iter()
                .any(|s| s.contains("Respond to this independent plain fixture request."))
        );
        "observed"
    } else {
        assert!(
            inputs
                .iter()
                .any(|s| s.contains(&format!("fixture observation {id} read ")))
        );
        let (hex, _) = values
            .next()
            .ok_or("no public vector")?
            .split_once(']')
            .ok_or("incomplete public vector")?;
        assert!(values.next().is_none());
        assert_eq!(hex.len(), N * 2);
        let x = decode(hex)?;
        if let Some(distributed) = recovered {
            // Decode only the original parent and fixed public feature row here.
            let a = decode(&PUBLIC[..2 * BYTES])?;
            assert_eq!(
                digest(&x),
                if distributed.grouped() && index != 0 {
                    SUCCESSOR
                } else {
                    VECTOR
                }
            );
            if let Some(native) = &distributed.native {
                let label = native.observe(index, &distributed.root, &a, &x)?;
                if index == 3
                    && let Some(copy) = &distributed.snapshot
                {
                    // No response has left this loopback callback yet.
                    copy.capture()?;
                }
                label
            } else {
                match index {
                    0 => invoke("first", &a, &x)?,
                    1 => {
                        let _paired = invoke("next", &a, &x)?;
                        let current = distributed.read("next")?;
                        invoke("next", &current, &x)?
                    }
                    3 => {
                        let current = distributed.read("renewed")?;
                        invoke("renewed", &current, &x)?
                    }
                    _ => return Err("unknown recovered route request".into()),
                }
            }
        } else {
            let bytes = decode(PUBLIC)?;
            let (a, tail) = bytes.split_at(BYTES);
            let (b, reference) = tail.split_at(BYTES);
            assert_eq!(x.as_slice(), reference);
            match index {
                0 => invoke("first", a, &x)?,
                1 => {
                    let paired = invoke("next", a, &x)?;
                    let active = invoke("next", b, &x)?;
                    assert_ne!(paired, active);
                    active
                }
                3 => invoke("renewed", b, &x)?,
                _ => return Err("unknown fixture request".into()),
            }
        }
    };
    if let Some(distributed) = recovered {
        let mut seen = distributed
            .replies
            .lock()
            .map_err(|_| "public reply state")?;
        assert_eq!(seen.len(), index);
        seen.push(answer);
    }
    Ok(responses::sse(vec![
        responses::ev_message_item_added(id, ""),
        responses::ev_output_text_delta(answer),
        responses::ev_assistant_message(id, answer),
        responses::ev_completed(id),
    ]))
}

pub(super) async fn observe(
    provider: &wiremock::MockServer,
    recovered: Option<Recovered>,
) -> responses::ResponseMock {
    let index = AtomicUsize::new(0);
    responses::mount_generated_sse(provider, 4, move |request| {
        match stream(
            index.fetch_add(1, Ordering::SeqCst),
            request,
            recovered.as_ref(),
        ) {
            Ok(reply) => reply,
            Err(error) => panic!("fixed local numerical response: {error:?}"),
        }
    })
    .await
}

// 1542 parent bytes, 1542 candidate bytes, 257 feature bytes. Input contains no labels.
const PUBLIC: &str = concat!(
    "c7fff2ffffff0a002a0009006eff1600fdff0000feffe1fffbfffeff00000300380011000b00e6ff83ffe7ff",
    "0c001300f3ff00002100e2ff06002000feffe5ff0500fdfff6ffe9ff030001002e00b7ff0c00efffffff0500",
    "0100ecff0700090002000900fdff1c0000000300fcfffcfff7ff06000b00dbfff8fff2ff2400eaff20000200",
    "fefffdff0d00f2ff1e006100f3ff140005003600030002002000e3fff8ffe3ff280000000100faff50000400",
    "2a0003000500fbff0a002800fcff0e000d00f6ff0000360004001f001300ffff2100fdffd8ff0800fdfff5ff",
    "fefffffff4ffe6ff0800f4ff0d00f6fff5ff2b0019000c00070000000f00f8ffeefff5fffafffaffffff0700",
    "0100090003001800fcffffff0900dfff1c000500fffff8fffdfffbffeeffe7ff03000600fdff0200f8fffeff",
    "1a00160016000f0003000b00f1ff1a0004000f005c000100bbfff1ff0300000000000600fefff5ff14000b00",
    "0200feff2300f8ff1000360004002100fefffbff0000fafff6fffcfffcfff7ff2700eeff12000200f7ff1800",
    "dbff0500e7ff0c004d00f2ffffffeffff3ff11000e00f2fff4ff0500120000000000f5ff0000e7ff00000000",
    "23000b0000000600fdffcfff0a00feff0000feff000006000100ebff18001700f9fff1ff030006003600fbff",
    "0100fafff4ffe7ff1000defffdff0800f5ff0900a7fffdff06000700070024000700eaff0a00e7fffdff2c00",
    "200006000500feff15000000faff0000eeff0400f0ff0d0021001200ebfffaffefff0e001e00e8ff1e00f4ff",
    "fcffeeffeeff04000100fcff2c00faff1200d7ff6900f1ff2a000500f1ff0d0028000f00fdfffdff00000200",
    "030000000300fdff0000faff0100efff4400e9ff12000200f1ffcbff100003000c0002000800fbffc6fff6ff",
    "ffffffffe4ff03000700f1ff12001000f4ffa7ff0000fdff0b00adff1100f9fffeff0000f2fffdffdefff0ff",
    "08000e000e000000b0ff0000f9ffe6fffeff2400fdff1500f8ff0f001b00030003004000ebfffeff0100f9ff",
    "0700faffcbfffefff3ffefff0000f8ff0a00e5ff0d0008000d00e5ff0300d7ff0d000400d6ff0900feffffff",
    "1300f4ff0500ddff2b00060009002400e3fff5fffdfff8fffdff05000300f5ff0500f1ffe2ff080030002300",
    "eeff00000000d0ff0d00f1ff0b00faffffff00000200e3ffdcff1b00feff06000300f0ff2800f8ffcdff0500",
    "dcff0300f7ff000008000500f6ff05001200f0ff00000100fdff12002700160000003200faffb8fff0ffffff",
    "0600090004000600ebff0000fbff0900fbff000012000000590000000000d4ff15000000f0fff6ff1f00edff",
    "03001200f2ffd4ff0200efff16000b00d7ff0500fdffcdfff4ff95ff0900000003001800f8ffe3fff3ff0200",
    "f5ff030017005000f9fff3ff0800e5ff150007001700ecffeffffaff6600cafffdfffbff04000a0005000800",
    "00000f00c4fffeffe9fffaff6c002e00fafffeff0000e3fff7ff00000600e5ff13002d00f7ff02000e00ebff",
    "0300edfffbffdfff0300e6fffcff0a00f2ffecffeafffaff0200f7ff0100e1ff0000faff060004000f00f9ff",
    "0600e1ff2000fcffdaff25001500eefffefff7fff0ff0600e7ffd8ff1700edfffbffe6fffafff8ffeeff0b00",
    "f8ff2800320000000200fbff0300ebffddfffefffbff1300f8fffbff1400eaffe5fffcff00001a00fbffe8ff",
    "07000300bcff06001300fffff4fff0fffefffeffccff2f00faff0b00faff030011000a00e9ff01000a000000",
    "f9fffeff2d00fefffefffaff1d00f5ff2800e9fff9ff1200fcff0300f8ff0e00f0fff6ff2400dcfffdfffcff",
    "eeff36000800fdff0b0001000300fefff1ffe5fff9ff0e00f5ffc5ffecfff9fffcfff1ffd4fff2ff54000400",
    "030001000000f8ff1f002f00d1fff7fff8fffeffedffe0fff9fffdfff7ff0400feff0e000000feff04000e00",
    "fffff7ffe8ff1200edff0100f7ffc0ff0f00fcffe8fffbfffbff1f0003000b000500ebffecff23000c000000",
    "e5ff05000000f9ff0000c1ff000000000a00dfff00000a000d0012000a00ffffeeff11002c00f8ff1000ffff",
    "ddff130002001200300007003600fcffffff0300f4ff21000d002f00010003000800e0ff09000a000600f1ff",
    "130074c88730d706eaf6760a07fe3351d2ce2ce0d6f4151521f620eb27f29e22cf31ce0380ca98f434f3c817",
    "0e1480d94412acd28d06a12612311609f5c53f16b70067e98109e2efaf0692e8c1bb9d5becac8cfe9c5452ba",
    "e60bc43970198be424fd20df0a05961ba2fc100381ff4a218f406b9e733d441b63a759fb21f9920b6c154ceb",
    "81ffa52a42bc371944ec43f0c52375c55df1f348241d1ef162f18cf48cf4bf16d6cbe6f1284200e823efab28",
    "93f1f0260de744fde606f0fb78db061c5b08672399f3f9e8c107e1c480335dd1f120ec0d2ffe8eed5414a705",
    "f6135ee659ef7801ba0efe44f0ff89ba2fea1415ce00471063ed340233c082285217ad2455fce2de27facc03",
    "1f021611b4e4aa0ae3f6ac2ba2dd3c07ed067bf126e6141ba8ff4111c4ed3701e2a1e0387c252ffdb411aaf1",
    "b3e20d1fcbfd1f15f0de460cd7e1dfb52d6873db620260220a11cdd3ff1aa216f3ea79fe4fd8d50e36199d20",
    "7afe18e103f61712eaf7fbff9aeac9153bfb5c2aa9da8b0d7803daeef5c1fe1eeb1e3af644fca50d510e9628",
    "18c993fb11e3ea20aa0c0c0f4ce46bf5251a37f01d0d202afcc84c0c482176d2e0524cf13dbcd53185d904f5",
    "30cc24ecae473cf204fbda1201f2151aebf34cf591fffd0a02deeb3524ec674912f753bfa418121cf3ca2ba9",
    "f522b3330505b5ca193039deed30acf146ef3e03750d95e952f45e22a1f9dc0d83f85f18e20a96dcd7f6e543",
    "aac4cc5c6ec09de24cf8ae06480179d39aacff7fda1102d0f41d5de9803a26dcfa01c1c59238b5dd6ff4ec2d",
    "ec161fd65612401c61e8e1fa8a43772449985e07a2a53853cefc29f15a12b4e5fc4052d9d1353c1504b59310",
    "7bc2352d7dfb69dd0e272c068100dcf8bbec8bf1482120c9c908552e25cc3fed4946824105dec0e016e10c02",
    "5e1d5bf03f264de97619eafdb4e896eadefa761a3b0c92105ee3002c64f673dd080166fbfe038b2aacb7b71d",
    "54c31930570cd3eaf8141f0076f78901f5060b0d030c64e6a32817dd48fade27f6f8dfdfa1c0b01b67231c3b",
    "2adb34eab4d4dd185212b609e3eb400a8d13a49cdc4f001c9309e7d98a09971e6ed7bc195aeb24fb68dd4d26",
    "91fc02f52007af03c748450ad1ac4c15c5b896310e26bb0041d9e6146cf87af2ec17fc16bdd031c28523d119",
    "751335f697f64cf093f5cc1af408f2f40502ac1232e9c904d1c40d36dd045aaab345471058316de9dbe4ace5",
    "461664049bed9ef7b71ad016cbdcd80bf81352ff66eca4e75c037714f4fb23ff0d0582147fe1d609edfb4e03",
    "f600eff8e1054c011a0deddadc1705fd70f3940f90fdaedbd02647eedaf05521a321e842db9a37b98159e9ed",
    "9f23d0bac22104e95b45bad1c813c8ed1efeb922adeb7ff1d8515cb941f5b3ffc5e95016a84d0afaceb833dd",
    "c6c128613a18e0c4d8227808611a02dd68ea7de492303d44d1b52b067300e914e4eaf312870b53e14310530b",
    "93e41c0b5f0d9ce74cff5b0bd2f5fe38c8e93cdddeec59d8133bb94fb5c107ef4105adfb30ffe2f639190af0",
    "e3d60433c6f504f4800ce8fe562083e70cf8897611dc79ad1f0309efdd0d0e255008ecd257dfc5effa3021fd",
    "dd2ed9d39801030c93f20fecf21701fc28ff400243fe0b10e1cf5c20772030edfdf2ccec213142e2a2231a02",
    "4bda36ad43396b19c42d9d01a8d06acdc550d5e11dedfef23e20002840b3a724850696e5c0138a2fe5e567ea",
    "17cf343165ff1ff25305960811f9bf22efe37623442ae5b1a4306adc3cf3460f00ebbd05c8f761e157265405",
    "33fd63fd20d28b1a4113a9d86c09041e27e1e0e2ac3c40bc2b149f2f110c68095eeaa8258426e8b3f500b82b",
    "06d372e7f606d511d313daeb45008ffbc6105df307fb51d9a32b62fd5eed9215e49890366930a5db4000b223",
    "800aec03dff02e10e00123ee4f30b2a8eb27eadbe0209203ae2970f5b3e0b4c0cd1d3c2102134fefbcfdca2a",
    "240766ce8dfb2fe3d0200dd5043855f2d006b0f5a60325e1291513090ee9c81986fda508a3be333826296af0",
    "54e699fbecfb1008570e2720e1d11afcc4f6750da597a9051c63d01a4ae04904c0dc691f4b0169e6233307e6",
    "ebeb8ee37230f60e07fac6f6ee02b425dad78df66b1732f2611c6e0efbd54c0523e49316e02d5a0085d1c23b",
    "4c365c3cff0000000000000000000000000000ff0000000000fe00000000000000000000000000000000ff00",
    "0000000000000000000000fe0000000000000000000000000000000000000000010000000001000000000000",
    "0000ff000000fe00000000000000000000000000000000000000000000000000000000000000000000000000",
    "0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000",
    "000000000000ff00000000000000000000000000000000000000000000000000000000000000000000000000",
    "00000000fe00000000000000000000000000000000000000000000000002ff0000ff00000000000008",
);
