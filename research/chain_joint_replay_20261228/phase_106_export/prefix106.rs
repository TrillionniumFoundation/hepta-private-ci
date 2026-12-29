//! Local opt-in bootstrap for one already exported public test case.
//! No external process, signer, port, credential, wallet or production owner.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{fs, io::Write, os::unix::fs::OpenOptionsExt, path::Path};
use trnm_pon_node::{
    ingress::pq_network::{PqNetworkPolicy, PqTlsPins},
    pq_application_v6::{ApplicationPolicy, GenesisAccount},
    Node, Packet, Settings,
};

const SOURCE: &str = "878b8f9bbdd03b642ff9745283126232fa83210e";
const MANIFEST: &str = include_str!("manifest.sha256");

fn sha(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}
fn text(v: &Value) -> &str {
    v.as_str().unwrap()
}
fn hash(v: &Value) -> [u8; 32] {
    hex::decode(text(v)).unwrap().try_into().unwrap()
}
fn read(file: &str) -> Vec<u8> {
    assert!(fs::symlink_metadata(file).unwrap().is_file());
    fs::read(file).unwrap()
}
fn main() {
    let manifest = read("manifest.json");
    assert_eq!(sha(&manifest), MANIFEST.trim());
    let m: Value = serde_json::from_slice(&manifest).unwrap();
    assert_eq!(m["schema"], "ordinary-pon-npq6-paired-material-v1");
    assert_eq!(m["chain_source"], SOURCE);
    assert_eq!(m["public_test_material"], true);
    assert_eq!(m["production_activation"], false);
    assert_eq!(m["target_admitted"], false);
    assert_eq!(m["application_profile"], "pon-native-pq-application-v6");
    let case = &m["cases"][0];
    assert_eq!(case["name"], "task");
    assert_eq!(case["expected_success"], true);
    let conf = read("application.json");
    let task = read("task.bin");
    assert_eq!(task.len(), 57412);
    assert_eq!(sha(&task), text(&case["packet_sha256"]));
    assert_eq!(sha(&conf), text(&m["configuration_sha256"]));
    let c: Value = serde_json::from_slice(&conf).unwrap();
    assert_eq!(c["schema"], "native-pq-application-local-config-v1");
    assert_eq!(c["owner_profile"], "network_v2");
    assert!(c.get("witness").is_none());
    assert_eq!(c["generation"], 1);
    let accounts: Vec<_> = c["accounts"]
        .as_array().unwrap().iter()
        .map(|row| GenesisAccount {
            spki: hex::decode(text(&row["spki"])).unwrap(),
            balance: row["balance"].as_u64().unwrap(),
        })
        .collect();
    let a = &c["application"];
    let policy = ApplicationPolicy {
        evaluators: a["evaluators"].as_array().unwrap().iter().map(hash).collect(),
        evaluation_profile: text(&a["evaluation_profile"]).to_owned(),
        model_profile: text(&a["model_profile"]).to_owned(),
    };
    let settings = Settings::native_pq_application_v6(
        &accounts, c["genesis_time"].as_u64().unwrap(), &policy,
    ).unwrap();
    assert!(settings.is_native_pq_application_v6());
    let peers: Vec<_> = c["peer_spkis"].as_array().unwrap().iter()
        .map(|key| hex::decode(text(key)).unwrap()).collect();
    let pins = PqTlsPins::new(hash(&c["ca_certificate_sha256"]), text(&c["server_name"]).to_owned()).unwrap();
    let network = PqNetworkPolicy::new_tls13(
        &settings, &hex::decode(text(&c["server_spki"])).unwrap(), 1, peers, pins,
    ).unwrap();
    for (key, id) in [
        ("network", settings.network()),
        ("parameters", settings.parameters()),
        ("genesis", settings.genesis()),
        ("network_policy", network.id()),
    ] {
        assert_eq!(id, hash(&m[key]));
        assert_eq!(id, hash(&c[key]));
    }
    // Check the public exported packet bytes, independent of any caller service.
    let mut checked = Vec::new();
    for (index, name) in ["task", "evaluator", "owner-mismatch", "provider-loader"]
        .iter().enumerate()
    {
        let row = &m["cases"][index];
        assert_eq!(row["name"], *name);
        let packet = read(&format!("{name}.bin"));
        assert!(packet.starts_with(b"PQP6"));
        assert_eq!(sha(&packet), text(&row["packet_sha256"]));
        let decoded = Packet::decode_for_settings(&packet, &settings).unwrap();
        assert_eq!(decoded.id().unwrap(), hash(&row["target_block"]));
        assert_eq!(decoded.header.height, if index == 1 { 16 } else { 2 });
        let encoded = decoded.encode_for_settings(&settings).unwrap();
        assert_eq!(packet, encoded);
        if index != 1 {
            assert_eq!(packet, task);
        }
        checked.push(json!({"name": name, "bytes": packet.len(), "height": decoded.header.height,
            "id": hex::encode(decoded.id().unwrap()), "sha256": sha(&encoded), "exact": true}));
    }
    let block = Packet::decode_for_settings(&task, &settings).unwrap();
    assert_eq!(block.id().unwrap(), hash(&case["target_block"]));
    assert_eq!(block.header.height, 2);
    let here = std::env::current_dir().unwrap();
    assert!(fs::symlink_metadata("source").unwrap().is_dir());
    assert!(fs::symlink_metadata("source/native.sqlite").unwrap().is_file());
    assert!(!Path::new("receiver").try_exists().unwrap());
    let source = Node::open_existing_with_pq_network(
        &here.join("source"), settings.clone(), 1, &network,
    ).unwrap();
    source.pq_network_status(&network).unwrap();
    let (tip, generation, _) = source.read_active().unwrap();
    assert_eq!(source.stats().unwrap()["height"], 1);
    assert_eq!(generation, 1);
    assert_eq!(block.header.parent, tip);
    let first = source.packet(tip).unwrap();
    assert_eq!(first.id().unwrap(), tip);
    assert_eq!(first.header.height, 1);
    assert_eq!(first.header.parent, settings.genesis());
    let prefix = first.encode_for_settings(&settings).unwrap();
    assert!(prefix.starts_with(b"PQP6"));
    let decoded = Packet::decode_for_settings(&prefix, &settings).unwrap();
    assert_eq!(decoded.encode_for_settings(&settings).unwrap(), prefix);
    assert_eq!(decoded.id().unwrap(), tip);
    assert_eq!(decoded.header.height, 1);
    assert_eq!(source.exact_packet_observation(&block).unwrap()["stored_exact"], false);
    drop(source);
    // Empty owner only. No admit or activation here: both are left to the pinned CLI.
    let receiver = Node::open_with_pq_network(&here.join("receiver"), settings.clone(), 1, &network).unwrap();
    receiver.pq_network_status(&network).unwrap();
    let (genesis, _, _) = receiver.read_active().unwrap();
    assert_eq!(genesis, settings.genesis());
    assert_eq!(receiver.stats().unwrap()["height"], 0);
    assert_eq!(receiver.exact_packet_observation(&first).unwrap()["stored_exact"], false);
    drop(receiver);
    let mut out = fs::OpenOptions::new().write(true).create_new(true).mode(0o600)
        .open("prefix.bin").unwrap();
    out.write_all(&prefix).unwrap();
    out.sync_all().unwrap();
    println!("{}", json!({
        "checks":checked, "prefix_exact":true, "source": SOURCE, "manifest_sha256": sha(&manifest),
        "task_sha256": sha(&task), "task_block": case["target_block"],
        "prefix_sha256": sha(&prefix), "prefix_bytes": prefix.len(),
        "prefix_block": hex::encode(tip), "fresh_tip": hex::encode(genesis),
        "source_height": 1, "receiver_height": 0, "admissions_by_helper": 0, "production": false
    }));
}
