impl Table {
    pub fn seen8(&self, history: u64) -> [bool; 256] {
        let mut seen = [false; 256];
        if let Some(row) = self.rows.get(&key(8, history)) {
            for &(label, n) in &row.cols {
                assert!(n > 0);
                seen[label as usize] = true;
            }
        }
        seen
    }
}
