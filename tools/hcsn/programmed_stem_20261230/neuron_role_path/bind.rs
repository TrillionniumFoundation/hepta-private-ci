// Appended in the experiment crate after the byte-identical prior host adapter.
pub fn host_config(
    art: &MemoryCellArtifactV1,
    u: Digest32,
    s: Digest32,
) -> (SparseConfig, NeuronRuntimeConfigV1, Vec<u8>) {
    config(art, u, s)
}
pub fn host_input(n: u64, prev: Digest32, x: &[i64]) -> NeuronTickInputV1 {
    input(n, prev, x)
}
pub fn handle(path: &str, new: bool) -> File {
    file(path, new)
}
