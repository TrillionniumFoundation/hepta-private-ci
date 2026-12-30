(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffc8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (or (not (= ((_ extract 63 57) abi_word_0) #b0000000))
               (bvule #b100000000000000000000000000000000000000000000000000000000
                      ((_ extract 56 0) abi_word_0))))
      (a!3 (or (not (= ((_ extract 63 57) abi_word_1) #b0000000))
               (bvule #b100000000000000000000000000000000000000000000000000000000
                      ((_ extract 56 0) abi_word_1))))
      (a!4 (or (not (= ((_ extract 63 57) abi_word_2) #b0000000))
               (bvule #b100000000000000000000000000000000000000000000000000000000
                      ((_ extract 56 0) abi_word_2))))
      (a!5 (or (not (= ((_ extract 63 57) abi_word_3) #b0000000))
               (bvule #b100000000000000000000000000000000000000000000000000000000
                      ((_ extract 56 0) abi_word_3))))
      (a!6 (or (not (= ((_ extract 63 57) abi_word_4) #b0000000))
               (bvule #b100000000000000000000000000000000000000000000000000000000
                      ((_ extract 56 0) abi_word_4))))
      (a!8 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                        (bvadd initial_rsp #x0000000000000008))
                     (= native_register_3 native_register_3)
                     (= native_register_5 native_register_5)
                     (= native_register_12 native_register_12)
                     (= native_register_13 native_register_13)
                     (= native_register_14 native_register_14)
                     (= native_register_15 native_register_15)))))
(let ((a!7 (bvor (ite (or (not a!2) (= abi_word_0 #x0100000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!3) (= abi_word_1 #x0100000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!4) (= abi_word_2 #x0100000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!5) (= abi_word_3 #x0100000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!6) (= abi_word_4 #x0100000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff))))
(let ((a!9 (and (not (= (bvnot a!7) #x0000000000000000)) a!8)))
  (or a!1 (and (= (bvnot a!7) #x0000000000000000) a!8) a!9 false)))))

(check-sat)
