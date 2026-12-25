(declare-fun publish_dst () (_ BitVec 64))
(declare-fun publish_dlen () (_ BitVec 64))
(declare-fun publish_work () (_ BitVec 64))
(declare-fun publish_wlen () (_ BitVec 64))
(declare-fun publish_initial_df () Bool)
(assert (or (= #x0000000000000000 publish_dlen)
    (distinct #x0000000000000000 publish_dst)))
(assert (or (= #x0000000000000000 publish_wlen)
    (distinct #x0000000000000000 publish_work)))
(assert (bvule publish_dst (bvsub #xffffffffffffffff publish_dlen)))
(assert (bvule publish_work (bvsub #xffffffffffffffff publish_wlen)))
(assert (or (bvule (bvadd publish_dst publish_dlen) publish_work)
    (bvule (bvadd publish_work publish_wlen) publish_dst)))
(assert (and (bvuge publish_dlen #x0000000000000100)
     (bvuge publish_wlen #x0000000000000120)))
(assert publish_initial_df)
(assert (or (distinct (bvadd (bvadd publish_work #x0000000000000020)
                     (ite publish_initial_df
                          #xffffffffffffffff
                          #x0000000000000001))
              (bvadd (bvadd publish_work #x0000000000000020) #x0000000000000001))
    (distinct (bvadd publish_dst
                     (ite publish_initial_df
                          #xffffffffffffffff
                          #x0000000000000001))
              (bvadd publish_dst #x0000000000000001))))

(check-sat)
