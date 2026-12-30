(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (= (bvor (ite (= abi_word_1 #x0000000000000000)
                         #x0000000000000001
                         #x0000000000000000)
                    (ite (= abi_word_3 #x0000000000000000)
                         #x0000000000000001
                         #x0000000000000000))
              #x0000000000000000))
      (a!2 (bvor (ite (= ((_ extract 63 32) abi_word_0) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_1) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_2) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_3) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!5 (or (not (= ((_ extract 63 32) abi_word_0) #x00000000))
               (= ((_ extract 31 0) abi_word_0) #xffffffff)))
      (a!6 (or (not (= ((_ extract 63 32) abi_word_1) #x00000000))
               (= ((_ extract 31 0) abi_word_1) #xffffffff)))
      (a!7 (or (not (= ((_ extract 63 32) abi_word_2) #x00000000))
               (= ((_ extract 31 0) abi_word_2) #xffffffff)))
      (a!8 (or (not (= ((_ extract 63 32) abi_word_3) #x00000000))
               (= ((_ extract 31 0) abi_word_3) #xffffffff)))
      (a!10 (or (not (bvule (bvmul abi_word_1 abi_word_2)
                            (bvmul abi_word_0 abi_word_3)))
                (= (bvmul abi_word_0 abi_word_3) (bvmul abi_word_1 abi_word_2)))))
(let ((a!3 (and a!1 (not (= (bvnot a!2) #x0000000000000000))))
      (a!9 (bvor (ite (or (not a!5) (= abi_word_0 #x00000000ffffffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!6) (= abi_word_1 #x00000000ffffffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!7) (= abi_word_2 #x00000000ffffffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!8) (= abi_word_3 #x00000000ffffffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff))))
(let ((a!4 (or (and a!1 (= (bvnot a!2) #x0000000000000000)) a!3 (not a!1) false))
      (a!11 (and a!1 (not (= (bvnot a!9) #x0000000000000000)) (not a!10)))
      (a!12 (and a!1 (not (= (bvnot a!9) #x0000000000000000)) a!10)))
(let ((a!13 (or (not a!1)
                a!11
                a!12
                (and a!1 (= (bvnot a!9) #x0000000000000000))
                false)))
  (or (not a!4) (not a!13)))))))

(check-sat)
