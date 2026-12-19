(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (bvule abi_word_2
                       (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_1)))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!2 (ite (bvule abi_word_3
                       (bvadd abi_word_0
                              (bvmul #xffffffffffffffff abi_word_1)
                              (bvmul #xffffffffffffffff abi_word_2)))
                #xfffffffffffffffe
                #xffffffffffffffff)))
(let ((a!3 (bvnot (bvor (ite (bvule abi_word_1 abi_word_0)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        a!1
                        a!2))))
(let ((a!4 (not (or (= a!3 #x0000000000000000) (not (= a!3 #x0000000000000000))))))
  (or (not (or true)) a!4)))))

(check-sat)
