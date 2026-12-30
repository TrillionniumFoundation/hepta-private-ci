(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 57) abi_word_0) #b0000000)
                     (bvule ((_ extract 56 0) abi_word_0)
                            #b100000000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!2 (ite (and (= ((_ extract 63 57) abi_word_1) #b0000000)
                     (bvule ((_ extract 56 0) abi_word_1)
                            #b100000000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (bvadd (bvmul (concat #x0000000 ((_ extract 63 28) abi_word_1))
                         (concat #x000000000 ((_ extract 27 0) abi_word_0)))
                  (bvmul (concat #x0000000 ((_ extract 63 28) abi_word_0))
                         (concat #x000000000 ((_ extract 27 0) abi_word_1)))))
      (a!4 ((_ extract 63 28)
             (bvmul (concat #x000000000 ((_ extract 27 0) abi_word_0))
                    (concat #x000000000 ((_ extract 27 0) abi_word_1)))))
      (a!5 (concat #x000000000
                   (bvadd (bvmul ((_ extract 27 0) abi_word_0)
                                 ((_ extract 55 28) abi_word_1))
                          (bvmul ((_ extract 27 0) abi_word_1)
                                 ((_ extract 55 28) abi_word_0)))))
      (a!9 (ite false
                #x0000000000000000
                (ite false
                     #x0000000000000000
                     (ite false
                          #x0000000000000000
                          (ite false #x0000000000000000 #x0000000000000000)))))
      (a!10 (or (not (= ((_ extract 63 57) abi_word_0) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_0))))
      (a!11 (or (not (= ((_ extract 63 57) abi_word_1) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_1))))
      (a!15 (ite false
                 initial_caller_bytes
                 (ite false
                      initial_caller_bytes
                      (ite false
                           initial_caller_bytes
                           (ite false initial_caller_bytes initial_caller_bytes))))))
(let ((a!6 (concat #x0000000
                   ((_ extract 63 28) (bvadd (concat #x0000000 a!4) a!5))))
      (a!12 (bvor (ite (or (not a!10) (= abi_word_0 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!11) (= abi_word_1 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!7 (bvadd (bvmul (concat #x0000000 ((_ extract 63 28) abi_word_0))
                         (concat #x0000000 ((_ extract 63 28) abi_word_1)))
                  (concat #x0000000 ((_ extract 63 28) a!3))
                  a!6))
      (a!16 (ite (not (= (bvnot a!12) #x0000000000000000))
                 initial_caller_bytes
                 (ite (= (bvnot a!12) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes))))
(let ((a!8 (ite (= (bvnot (bvor a!1 a!2)) #x0000000000000000)
                #xffffffffffffffff
                a!7))
      (a!13 (ite (not (= (bvnot a!12) #x0000000000000000))
                 a!7
                 (ite (= (bvnot a!12) #x0000000000000000)
                      #xffffffffffffffff
                      #x0000000000000000))))
(let ((a!14 (and (not (or false false false false false false))
                 (distinct (ite true a!8 (ite false #x0000000000000000 a!9))
                           a!13))))
  (or (distinct (or false false false false false false) (or false))
      a!14
      (distinct (ite true
                     initial_caller_bytes
                     (ite false initial_caller_bytes a!15))
                a!16))))))))

(check-sat)
