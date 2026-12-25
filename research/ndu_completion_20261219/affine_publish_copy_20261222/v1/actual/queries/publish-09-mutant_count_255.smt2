(declare-fun publish_dst () (_ BitVec 64))
(declare-fun publish_dlen () (_ BitVec 64))
(declare-fun publish_work () (_ BitVec 64))
(declare-fun publish_wlen () (_ BitVec 64))
(declare-fun publish_observer () (_ BitVec 64))
(declare-fun publish_initial_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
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
(assert (let ((a!1 (ite (bvult (bvsub publish_observer publish_dst) #x00000000000000ff)
                (select publish_initial_bytes
                        (bvadd publish_work
                               #x0000000000000020
                               (bvsub publish_observer publish_dst)))
                (select publish_initial_bytes publish_observer)))
      (a!2 (ite (and (bvuge publish_observer publish_dst)
                     (bvult publish_observer
                            (bvadd publish_dst #x0000000000000100)))
                (select publish_initial_bytes
                        (bvadd publish_work
                               #x0000000000000020
                               (bvsub publish_observer publish_dst)))
                (select publish_initial_bytes publish_observer))))
  (distinct a!1 a!2)))

(check-sat)
