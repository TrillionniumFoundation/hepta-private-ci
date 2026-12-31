
// Observable counts and a lower bound for payload allocations, independent of map hash order.
impl Table {
    pub fn volume(&self)->[usize;5] {
        let pairs=self.rows.values().map(|x|x.cols.len()).sum::<usize>();
        let capacity=self.rows.values().map(|x|x.cols.capacity()).sum::<usize>();
        let payload=self.rows.len()*std::mem::size_of::<(u128,Row)>()+
                    capacity*std::mem::size_of::<(u8,u32)>();
        [self.rows.len(),pairs,capacity,payload,4+14*pairs]
    }
}
