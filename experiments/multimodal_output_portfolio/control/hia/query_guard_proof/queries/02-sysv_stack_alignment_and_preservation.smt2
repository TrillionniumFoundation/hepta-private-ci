(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffc8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (ite (bvule abi_word_2
                       (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_1)))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (ite (bvule abi_word_3
                       (bvadd abi_word_0
                              (bvmul #xffffffffffffffff abi_word_1)
                              (bvmul #xffffffffffffffff abi_word_2)))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                        (bvadd initial_rsp #x0000000000000008))
                     (= native_register_3 native_register_3)
                     (= native_register_5 native_register_5)
                     (= native_register_12 native_register_12)
                     (= native_register_13 native_register_13)
                     (= native_register_14 native_register_14)
                     (= native_register_15 native_register_15)))))
(let ((a!4 (bvnot (bvor (ite (bvule abi_word_1 abi_word_0)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        a!2
                        a!3))))
  (or a!1
      (and (= a!4 #x0000000000000000) a!5)
      (and (not (= a!4 #x0000000000000000)) a!5)
      false))))

(check-sat)
