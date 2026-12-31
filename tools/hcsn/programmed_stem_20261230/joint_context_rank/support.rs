
impl Table {
    pub fn support(&self, h: u64) -> u32 {
        self.rows.get(&key(8,h)).map_or(0, |row| row.sum)
    }
}
