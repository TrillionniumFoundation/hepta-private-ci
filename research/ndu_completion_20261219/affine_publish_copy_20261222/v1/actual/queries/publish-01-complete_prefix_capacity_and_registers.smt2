(declare-fun publish_dst () (_ BitVec 64))
(declare-fun publish_dlen () (_ BitVec 64))
(declare-fun publish_work () (_ BitVec 64))
(declare-fun publish_wlen () (_ BitVec 64))
(assert (or (= #x0000000000000000 publish_dlen)
    (distinct #x0000000000000000 publish_dst)))
(assert (or (= #x0000000000000000 publish_wlen)
    (distinct #x0000000000000000 publish_work)))
(assert (bvule publish_dst (bvsub #xffffffffffffffff publish_dlen)))
(assert (bvule publish_work (bvsub #xffffffffffffffff publish_wlen)))
(assert (or (bvule (bvadd publish_dst publish_dlen) publish_work)
    (bvule (bvadd publish_work publish_wlen) publish_dst)))
(assert (let ((a!1 (and true
                (or (bvult #x0000000000000000 publish_dlen)
                    (= #x0000000000000000
                       (bvsub #x0000000000000000 publish_dlen)))))
      (a!2 (or (bvult #x0000000000000100
                      (bvsub publish_dlen #x0000000000000000))
               (= #x0000000000000000
                  (bvsub #x0000000000000100
                         (bvsub publish_dlen #x0000000000000000)))))
      (a!4 (or (bvult #x0000000000000100
                      (bvsub publish_wlen #x0000000000000020))
               (= #x0000000000000000
                  (bvsub #x0000000000000100
                         (bvsub publish_wlen #x0000000000000020)))))
      (a!6 (not (or (bvult #x0000000000000020 publish_wlen)
                    (= #x0000000000000000
                       (bvsub #x0000000000000020 publish_wlen)))))
      (a!7 (not (or (bvult #x0000000000000000 publish_dlen)
                    (= #x0000000000000000
                       (bvsub #x0000000000000000 publish_dlen)))))
      (a!13 (or (distinct publish_dst publish_dst)
                (distinct publish_dlen publish_dlen)
                (distinct publish_work publish_work)
                (distinct publish_wlen publish_wlen)
                (distinct publish_wlen publish_wlen)
                (distinct publish_work publish_work)
                (distinct #x0000000000000000 #x0000000000000000)
                (distinct #x0000000000000020 #x0000000000000020)
                (distinct #x0000000000000100 #x0000000000000100))))
(let ((a!3 (and (and a!1 a!2)
                (or (bvult #x0000000000000020 publish_wlen)
                    (= #x0000000000000000
                       (bvsub #x0000000000000020 publish_wlen))))))
(let ((a!5 (and (and a!3 a!4)
                (not (= #x0000000000000000
                        (bvand #x0000000000000100 #x0000000000000100)))))
      (a!9 (distinct (or (and a!3 (not a!4))
                         (and (and a!1 a!2) a!6)
                         (and a!1 (not a!2))
                         (and true a!7))
                     (not (and (bvuge publish_dlen #x0000000000000100)
                               (bvuge publish_wlen #x0000000000000120)))))
      (a!11 (and (and (and a!3 a!4)
                      (= #x0000000000000000
                         (bvand #x0000000000000100 #x0000000000000100)))
                 (or (distinct publish_dst publish_dst)
                     (distinct publish_dlen publish_dlen)
                     (distinct publish_work publish_work)
                     (distinct publish_wlen publish_wlen)
                     (distinct publish_wlen publish_wlen)
                     (distinct publish_work publish_work)
                     (distinct #x0000000000000000 #x0000000000000000)
                     (distinct #x0000000000000020 #x0000000000000020)
                     (distinct #x0000000000000100 #x0000000000000100)
                     true))))
(let ((a!8 (or (and (and a!3 a!4)
                    (= #x0000000000000000
                       (bvand #x0000000000000100 #x0000000000000100)))
               a!5
               (and a!3 (not a!4))
               (and (and a!1 a!2) a!6)
               (and a!1 (not a!2))
               (and true a!7)))
      (a!10 (or (and (and a!3 a!4)
                     (= #x0000000000000000
                        (bvand #x0000000000000100 #x0000000000000100)))
                a!5))
      (a!12 (and a!5
                 (or (distinct publish_dst publish_dst)
                     (distinct publish_dlen publish_dlen)
                     (distinct publish_work publish_work)
                     (distinct publish_wlen publish_wlen)
                     (distinct publish_wlen publish_wlen)
                     (distinct publish_work publish_work)
                     (distinct #x0000000000000000 #x0000000000000000)
                     (distinct #x0000000000000020 #x0000000000000020)
                     (distinct #x0000000000000100 #x0000000000000100)
                     (distinct (bvadd publish_dst #x0000000000000000)
                               publish_dst)
                     (distinct (bvadd publish_work #x0000000000000020)
                               (bvadd publish_work #x0000000000000020))
                     (distinct #x0000000000000100 #x0000000000000100)
                     (distinct #x0000000000000020 #x0000000000000020)
                     (distinct false false)))))
  (or (not a!8)
      a!9
      (distinct a!10
                (and (bvuge publish_dlen #x0000000000000100)
                     (bvuge publish_wlen #x0000000000000120)))
      a!11
      a!12
      (and (and a!3 (not a!4)) a!13)
      (and (and (and a!1 a!2) a!6) a!13)
      (and (and a!1 (not a!2)) a!13)
      (and (and true a!7) a!13)))))))

(check-sat)
