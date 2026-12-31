//! Complete file observations around calls to the unchanged cache I/O methods.
use serde::Deserialize;
use serde_json::json;
use serde_json::Value;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

#[derive(Debug, Deserialize)]
pub struct Setup {
    pub kind: String,
    #[serde(default)]
    pub raw: String,
}

pub fn prepare(root: &Path, setup: &Setup, entry: &crate::cache::ModelsCacheEntry) -> PathBuf {
    fs::create_dir(root).unwrap();
    let parent = root.join("catalog");
    match setup.kind.as_str() {
        "missing" => {}
        "entry" => {
            fs::create_dir(&parent).unwrap();
            fs::write(
                parent.join("models.json"),
                serde_json::to_vec_pretty(entry).unwrap(),
            )
            .unwrap();
        }
        "raw" => {
            fs::create_dir(&parent).unwrap();
            fs::write(parent.join("models.json"), setup.raw.as_bytes()).unwrap();
        }
        "directory" => {
            fs::create_dir_all(parent.join("models.json")).unwrap();
        }
        "parent-file" => {
            fs::write(&parent, b"original parent is a file\n").unwrap();
        }
        "nonempty-directory" => {
            fs::create_dir_all(parent.join("models.json")).unwrap();
            fs::write(
                parent.join("models.json/child"),
                b"preserved directory child\n",
            )
            .unwrap();
        }
        other => panic!("unknown cache setup {other}"),
    }
    parent.join("models.json")
}

fn hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut text = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        text.push(char::from(DIGITS[usize::from(byte >> 4)]));
        text.push(char::from(DIGITS[usize::from(byte & 15)]));
    }
    text
}

fn visit(root: &Path, path: &Path, rows: &mut Vec<Value>) {
    let metadata = fs::symlink_metadata(path).unwrap();
    let relative = path.strip_prefix(root).unwrap().to_str().unwrap();
    let mode = metadata.permissions().mode() & 0o7777;
    if metadata.is_dir() {
        rows.push(json!({"path": relative, "kind": "directory", "mode": mode}));
        let mut children: Vec<_> = fs::read_dir(path)
            .unwrap()
            .map(|entry| entry.unwrap().path())
            .collect();
        children.sort();
        for child in children {
            visit(root, &child, rows);
        }
    } else if metadata.is_file() {
        let bytes = fs::read(path).unwrap();
        rows.push(json!({
            "path": relative, "kind": "file", "mode": mode,
            "bytes": bytes.len(), "content_hex": hex(&bytes)
        }));
    } else if metadata.file_type().is_symlink() {
        rows.push(json!({
            "path": relative, "kind": "symlink", "mode": mode,
            "target": fs::read_link(path).unwrap().to_str().unwrap()
        }));
    } else {
        panic!("unexpected special file in isolated cache case");
    }
}

pub fn snapshot(root: &Path) -> Vec<Value> {
    let mut rows = Vec::new();
    visit(root, root, &mut rows);
    rows
}
