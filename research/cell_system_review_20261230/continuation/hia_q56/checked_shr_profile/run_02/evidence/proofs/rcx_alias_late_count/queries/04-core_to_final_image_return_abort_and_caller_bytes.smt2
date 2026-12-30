(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite true
                (bvlshr abi_word_0
                        (concat #b0000000000000000000000000000000000000000000000000000000000
                                ((_ extract 5 0) abi_word_0)))
                (ite false #x0000000000000000 #x0000000000000000)))
      (a!2 ((_ extract 5 0)
             (bvlshr abi_word_0
                     (concat #b0000000000000000000000000000000000000000000000000000000000
                             ((_ extract 5 0) abi_word_0))))))
(let ((a!3 (distinct a!1
                     (ite true
                          (bvlshr abi_word_0
                                  (concat #b0000000000000000000000000000000000000000000000000000000000
                                          a!2))
                          #x0000000000000000))))
  (or (distinct (or false false) (or false))
      (and (not (or false false)) a!3)
      (distinct (ite true
                     initial_caller_bytes
                     (ite false initial_caller_bytes initial_caller_bytes))
                (ite true initial_caller_bytes initial_caller_bytes))))))

(check-sat)
