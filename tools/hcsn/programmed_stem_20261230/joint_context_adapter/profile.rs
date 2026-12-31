// Appended to the scratch copy of kn.rs. Inspects table storage without altering it.
impl Table {
    pub fn observed_shape(&self) -> [usize; 6] {
        use std::mem::size_of;
        let n = self.rows.len();
        let cap = self.rows.capacity();
        let items: usize = self.rows.values().map(|r| r.cols.len()).sum();
        let reserve: usize = self.rows.values().map(|r| r.cols.capacity()).sum();
        let pair = size_of::<(u128, Row)>();
        let col = size_of::<(u8, u32)>();
        [
            n,
            items,
            4 + 14 * items,
            n * pair + items * col,
            cap * pair + reserve * col,
            cap,
        ]
    }
}
