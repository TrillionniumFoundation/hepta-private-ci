//! Compare parsing to a complete read on an identical private, single-agent fixture.
use std::hint::black_box;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let root = PathBuf::from(args.next().ok_or("directory")?).canonicalize()?;
    let mode = args.next().ok_or("operation")?;
    let n: u32 = args.next().ok_or("repetitions")?.parse()?;
    assert!(n > 0 && args.next().is_none());
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = AgentManifest::new(
        id.clone(),
        WorkspaceBinding::new(workspace, &fleet)?,
        ResourceBudget::local_default(),
    )?;
    let record = registry.register(manifest)?;
    let raw = std::fs::read_to_string(record.layout.agent_config())?;
    let reference = raw.clone();
    let read = || -> Result<(), Box<dyn std::error::Error>> {
        match mode.as_str() {
            "decode" => {
                let value: AgentManifest = toml::from_str(black_box(&raw))?;
                assert_eq!(black_box(value), record.manifest);
            }
            "copy" => {
                let source = black_box(raw.as_str());
                assert_eq!(black_box(reference.as_str()), source);
                assert_eq!(black_box(record.manifest.clone()), record.manifest);
            }
            "load" => assert_eq!(black_box(registry.load_agent(&id)?), record),
            _ => return Err("operation".into()),
        }
        Ok(())
    };
    for _ in 0..16 {
        read()?;
    }
    let start = Instant::now();
    for _ in 0..n {
        read()?;
    }
    let elapsed = start.elapsed().as_nanos();
    println!("{mode} {n} {} {elapsed}", raw.len());
    Ok(())
}
