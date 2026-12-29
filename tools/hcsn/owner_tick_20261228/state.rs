// Included alongside the unchanged two-state forward kernel.
impl Model {
    pub fn snapshot(&self) -> Vec<f32> {
        self.layers.iter().flat_map(|l|l.boundary.iter().chain(l.ready.iter())).copied().collect()
    }
    pub fn restore(&mut self,values:&[f32]) {
        assert!(values.iter().all(|v|(0.0..=1.0).contains(v)));
        let mut chunks=values.chunks_exact(self.project.bias.len());
        for layer in &mut self.layers {
            layer.boundary.copy_from_slice(chunks.next().unwrap());
            layer.ready.copy_from_slice(chunks.next().unwrap());
        }
        assert!(chunks.next().is_none() && chunks.remainder().is_empty());
    }
}
