//! Explicit privileged fixture: actual root owner, ordinary runner client.
//! Only this helper's newly created root is ever modified by its root process.
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;
use std::process::Child;
use std::process::ChildStdin;
use std::process::ChildStdout;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use ed25519_dalek::Signature;
use ed25519_dalek::SigningKey;
use ed25519_dalek::VerifyingKey;
use serde_json::Value;
use serde_json::json;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use crate::protocol::*;

const DRIVER: &str = r#"import hashlib,json,os,pathlib,signal,socket,struct,subprocess,sys,tempfile,time
def require(value,message):
    if not value: raise RuntimeError(message)
def send(value):
    print(json.dumps(value,separators=(",",":")),flush=True)
def read_input():
    raw=sys.stdin.buffer.readline(16385)
    if not raw: return None
    require(len(raw)<=16384 and raw.endswith(b"\n"),"fixture input bound")
    return json.loads(raw)
def receive(stream,size):
    data=b""
    while len(data)<size:
        chunk=stream.recv(size-len(data))
        require(bool(chunk),"owner closed fixture response")
        data+=chunk
    return data
require(os.getuid()==0 and os.geteuid()==0,"fixture owner must actually run as root")
inputs=read_input()
binary=pathlib.Path(inputs["binary"])
require(binary.is_absolute() and binary.resolve(strict=True)==binary and binary.is_file(),"fixed owner executable path")
config=inputs["config"]
require(config["owner_uid"]==0 and config["client_uid"]!=0,"separate actual client UID")
directory=tempfile.TemporaryDirectory(prefix="hdo-",dir=str(pathlib.Path("/tmp").resolve()))
parent=pathlib.Path(directory.name)
os.chmod(parent,0o711)
private=parent/"private";private.mkdir(mode=0o700)
endpoint=parent/"endpoint";endpoint.mkdir()
os.chown(endpoint,0,config["socket_gid"]);os.chmod(endpoint,0o2710)
config["socket"]=str(endpoint/"owner.sock")
raw=json.dumps(config,separators=(",",":")).encode()
def private_file(path,data,mode=0o600,gid=None):
    with path.open("xb") as stream: stream.write(data)
    if gid is not None: os.chown(path,0,gid)
    os.chmod(path,mode)
private_file(private/"owner.json",raw)
private_file(private/"signing.key",bytes([93])*32)
child=None
cleaned=False
try:
    initialized=subprocess.run([str(binary),"--initialize",str(private)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
    require(initialized.returncode==0,"actual owner initialization failed: "+initialized.stderr.decode(errors="replace"))
    descriptor=parent/"descriptor.json"
    private_file(descriptor,initialized.stdout,0o640,config["socket_gid"])
    logs=[(parent/name).open("xb") for name in ["owner.stdout","owner.stderr"]]
    child=subprocess.Popen([str(binary),"--serve",str(private)],stdout=logs[0],stderr=logs[1])
    deadline=time.monotonic()+5
    while not pathlib.Path(config["socket"]).exists():
        require(child.poll() is None and time.monotonic()<deadline,"actual owner did not create endpoint")
        time.sleep(0.01)
    meta=pathlib.Path(config["socket"]).stat()
    require(meta.st_uid==0 and meta.st_gid==config["socket_gid"] and meta.st_mode&0o7777==0o660,"actual endpoint identity")
    send({"ready":True,"descriptor":str(descriptor),"private_root":str(private),"config":config,
          "config_sha256":hashlib.sha256(raw).hexdigest(),"owner_pid":child.pid})
    while True:
        command=read_input()
        if command is None or command=={"action":"stop"}: break
        require(set(command)=={"action","request"} and command["action"]=="revoke","only explicit revoke or stop is accepted")
        request=command["request"]
        require(request["action"]=={"action":"revoke"},"fixture cannot request client grants")
        wire=json.dumps(request,separators=(",",":")).encode()
        require(len(wire)<=16384,"operator request bound")
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as stream:
            stream.settimeout(3);stream.connect(config["socket"])
            stream.sendall(struct.pack("!I",len(wire))+wire)
            size=struct.unpack("!I",receive(stream,4))[0]
            require(0<size<=16384,"operator response bound")
            reply=json.loads(receive(stream,size))
        require(reply["body"]["grant"] is None and reply["body"]["peer_uid"]==0,"operator must not receive grant")
        send({"reply":reply})
finally:
    errors=[]
    try:
        if child is not None:
            if child.poll() is None:
                child.terminate()
                try: child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill();child.wait(timeout=5)
            require(child.returncode==0,"owner shutdown failed")
    except BaseException as error:
        errors.append(type(error).__name__+": "+str(error))
    for stream in locals().get("logs",[]): stream.close()
    logs_info={}
    try:
        signed=json.loads((private/"current.json").read_bytes())
        token=signed["body"]["token"].encode()
        for name in ["owner.stdout","owner.stderr"]:
            path=parent/name
            if path.exists():
                content=path.read_bytes()
                require(token not in content,"private token leaked to owner log")
                logs_info[name]={"bytes":len(content),"sha256":hashlib.sha256(content).hexdigest()}
        require(not pathlib.Path(config["socket"]).exists(),"owner did not remove its endpoint")
    except BaseException as error:
        errors.append(type(error).__name__+": "+str(error))
    try:
        directory.cleanup();cleaned=not parent.exists()
        require(cleaned,"owned root fixture cleanup failed")
    except BaseException as error:
        errors.append(type(error).__name__+": "+str(error))
    send({"stopped":True,"cleaned":cleaned,"owner_exit":None if child is None else child.returncode,
          "logs":logs_info,"errors":errors})
    require(not errors,"root fixture shutdown or cleanup failed")
"#;

// Until the ready frame is fully checked, closing the local pipes sends EOF.
// Wait for this owned driver on every early return. Its cleanup remains a
// best-effort failure-path observation unless its explicit receipt is checked.
struct StartingDriver(Option<Child>);

impl Drop for StartingDriver {
    fn drop(&mut self) {
        if let Some(mut child) = self.0.take() {
            drop(child.stdin.take());
            match child.wait() {
                Ok(status) => eprintln!("owned dev owner startup rejected; driver exit: {status}"),
                Err(error) => eprintln!("owned dev owner startup cleanup wait failed: {error}"),
            }
        }
    }
}

pub(crate) struct OwnerFixture {
    child: Option<Child>,
    input: Option<ChildStdin>,
    output: BufReader<ChildStdout>,
    pub(crate) descriptor: PathBuf,
    pub(crate) private_root: PathBuf,
    config: Config,
    config_sha256: Sha256Digest,
}

fn line(reader: &mut BufReader<ChildStdout>) -> anyhow::Result<Value> {
    let mut raw = Vec::new();
    reader
        .take(u64::try_from(MAX_FRAME)? + 1)
        .read_until(b'\n', &mut raw)?;
    anyhow::ensure!(
        raw.len() <= MAX_FRAME && raw.ends_with(b"\n"),
        "fixture driver response bound"
    );
    Ok(serde_json::from_slice(&raw)?)
}

impl OwnerFixture {
    pub(crate) fn start(owner: &AgentId, cut: &CognitiveRecoveryAnchor) -> anyhow::Result<Self> {
        let uid = rustix::process::getuid().as_raw();
        anyhow::ensure!(
            uid != 0 && uid == rustix::process::geteuid().as_raw(),
            "fixture client must be ordinary real UID"
        );
        let config = json!({
            "domain": DOMAIN, "owner_uid": 0, "client_uid": uid,
            "socket_gid": rustix::process::getgid().as_raw(),
            "verifying_key": SigningKey::from_bytes(&[93; 32]).verifying_key().to_bytes(),
            "lease": {"agent_id":owner,"authority_epoch":1,"owner_epoch":1,
                "lease_id":"physical-dev-memory-fixture","generation":1,
                "expires_at_unix_seconds":SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs()+600},
            "initial_cut":cut,
        });
        let binary = codex_utils_cargo_bin::cargo_bin("hepta-dev-memory-owner")?.canonicalize()?;
        let child = Command::new("sudo")
            .args(["-n", "/usr/bin/python3", "-c", DRIVER])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()?;
        let mut starting = StartingDriver(Some(child));
        let child = starting.0.as_mut().context("starting fixture child")?;
        let mut input = child.stdin.take().context("fixture stdin")?;
        let mut request = serde_json::to_vec(&json!({"binary":binary,"config":config}))?;
        request.push(b'\n');
        input.write_all(&request)?;
        input.flush()?;
        let mut output = BufReader::new(child.stdout.take().context("fixture stdout")?);
        let ready = line(&mut output)?;
        anyhow::ensure!(ready["ready"] == true, "root fixture did not become ready");
        let descriptor = PathBuf::from(ready["descriptor"].as_str().context("descriptor path")?);
        let private_root = PathBuf::from(ready["private_root"].as_str().context("private root")?);
        let config: Config = serde_json::from_value(ready["config"].clone())?;
        let config_sha256 = Sha256Digest::parse(
            ready["config_sha256"]
                .as_str()
                .context("config digest")?
                .to_string(),
        )
        .map_err(anyhow::Error::msg)?;
        anyhow::ensure!(
            config.owner_uid == 0 && config.client_uid == uid,
            "actual owner/client identity differs"
        );
        Ok(Self {
            child: starting.0.take(),
            input: Some(input),
            output,
            descriptor,
            private_root,
            config,
            config_sha256,
        })
    }

    fn request(&self, expected: Option<Head>, action: Action) -> anyhow::Result<Request> {
        let mut nonce = [0; 32];
        std::fs::File::open("/dev/urandom")?.read_exact(&mut nonce)?;
        anyhow::ensure!(nonce != [0; 32], "fixture nonce unavailable");
        Ok(Request {
            domain: DOMAIN.to_string(),
            config_sha256: self.config_sha256.clone(),
            lease: self.config.lease.clone(),
            nonce,
            expected,
            action,
        })
    }

    fn verify(&self, request: &Request, reply: Signed<Reply>, uid: u32) -> anyhow::Result<Head> {
        VerifyingKey::from_bytes(&self.config.verifying_key)?.verify_strict(
            &signing_bytes("reply", &reply.body)?,
            &Signature::from_slice(&reply.signature)?,
        )?;
        anyhow::ensure!(
            reply.body.peer_uid == uid
                && reply.body.server_nonce != [0; 32]
                && reply.body.grant.is_none()
                && reply.body.request_digest
                    == Sha256Digest::for_bytes(&signing_bytes("request", request)?)
                && signing_bytes("request", &reply.body.request)?
                    == signing_bytes("request", request)?,
            "actual signed owner reply binding differs"
        );
        Ok(reply.body.head)
    }

    pub(crate) async fn start_incomplete_request(&self) -> anyhow::Result<tokio::net::UnixStream> {
        let mut stream = tokio::net::UnixStream::connect(&self.config.socket).await?;
        anyhow::ensure!(
            stream.peer_cred()?.uid() == self.config.owner_uid,
            "dev owner server peer UID differs"
        );
        stream.write_u32(1).await?;
        Ok(stream)
    }

    pub(crate) async fn current(&self) -> anyhow::Result<Head> {
        let request = self.request(/*expected*/ None, Action::Current)?;
        let raw = serde_json::to_vec(&request)?;
        let reply = tokio::time::timeout(Duration::from_secs(3), async {
            let mut stream = tokio::net::UnixStream::connect(&self.config.socket).await?;
            anyhow::ensure!(
                stream.peer_cred()?.uid() == 0,
                "actual owner server is not root fixture"
            );
            stream.write_u32(u32::try_from(raw.len())?).await?;
            stream.write_all(&raw).await?;
            let size = usize::try_from(stream.read_u32().await?)?;
            anyhow::ensure!(size > 0 && size <= MAX_FRAME, "owner response frame");
            let mut bytes = vec![0; size];
            stream.read_exact(&mut bytes).await?;
            Ok::<Signed<Reply>, anyhow::Error>(serde_json::from_slice(&bytes)?)
        })
        .await??;
        self.verify(&request, reply, self.config.client_uid)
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

    pub(crate) fn stop(&mut self) -> anyhow::Result<()> {
        if self.child.is_none() {
            return Ok(());
        }
        let mut child = self.child.take().context("fixture child")?;
        let mut input = self.input.take().context("fixture input closed")?;
        let sent = input
            .write_all(b"{\"action\":\"stop\"}\n")
            .and_then(|()| input.flush());
        drop(input);
        let response = line(&mut self.output);
        let status = child.wait()?;
        sent?;
        let response = response?;
        anyhow::ensure!(
            response["stopped"] == true
                && response["cleaned"] == true
                && response["owner_exit"] == 0
                && response["errors"] == json!([]),
            "actual owner cleanup failed: {response}"
        );
        anyhow::ensure!(status.success(), "root fixture process failed");
        Ok(())
    }
}

impl Drop for OwnerFixture {
    fn drop(&mut self) {
        if let Err(error) = self.stop() {
            eprintln!("owned dev owner fixture cleanup failed: {error}");
        }
    }
}
