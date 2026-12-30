(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (or (not (= ((_ extract 63 7) abi_word_1)
                       #b000000000000000000000000000000000000000000000000000000000))
               (bvule #b1000000 ((_ extract 6 0) abi_word_1)))))
(let ((a!2 (ite (not a!1)
                (bvlshr abi_word_0
                        (concat #b0000000000000000000000000000000000000000000000000000000000
                                ((_ extract 5 0) abi_word_1)))
                #x0000000000000000))
      (a!4 (distinct (ite (not a!1)
                          initial_caller_bytes
                          (ite a!1 initial_caller_bytes initial_caller_bytes))
                     (ite a!1
                          initial_caller_bytes
                          (ite (not a!1)
                               initial_caller_bytes
                               initial_caller_bytes)))))
(let ((a!3 (and (not (or a!1 false))
                (distinct (ite (not a!1)
                               (bvlshr abi_word_0 abi_word_1)
                               (ite a!1 #x0000000000000000 #x0000000000000000))
                          (ite a!1 #x0000000000000000 a!2)))))
  (or (distinct (or a!1 false) (or a!1 false)) a!3 a!4)))))

(check-sat)
