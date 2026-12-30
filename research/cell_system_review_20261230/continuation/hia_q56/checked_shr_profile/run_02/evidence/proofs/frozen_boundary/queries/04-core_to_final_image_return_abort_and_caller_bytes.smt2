(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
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
      (a!3 (ite (and (= ((_ extract 63 57) abi_word_2) #b0000000)
                     (bvule ((_ extract 56 0) abi_word_2)
                            #b100000000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!4 (ite (and (= ((_ extract 63 57) abi_word_3) #b0000000)
                     (bvule ((_ extract 56 0) abi_word_3)
                            #b100000000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (ite (and (= ((_ extract 63 57) abi_word_4) #b0000000)
                     (bvule ((_ extract 56 0) abi_word_4)
                            #b100000000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!6 (bvadd (bvmul (concat #x0000000 ((_ extract 63 28) abi_word_1))
                         (concat #x000000000 ((_ extract 27 0) abi_word_4)))
                  (bvmul (concat #x0000000 ((_ extract 63 28) abi_word_4))
                         (concat #x000000000 ((_ extract 27 0) abi_word_1)))))
      (a!7 ((_ extract 63 28)
             (bvmul (concat #x000000000 ((_ extract 27 0) abi_word_1))
                    (concat #x000000000 ((_ extract 27 0) abi_word_4)))))
      (a!8 (concat #x000000000
                   (bvadd (bvmul ((_ extract 27 0) abi_word_4)
                                 ((_ extract 55 28) abi_word_1))
                          (bvmul ((_ extract 27 0) abi_word_1)
                                 ((_ extract 55 28) abi_word_4)))))
      (a!10 ((_ extract 55 28)
              (bvmul (concat #x000000000 ((_ extract 27 0) abi_word_1))
                     (concat #x000000000 ((_ extract 27 0) abi_word_4)))))
      (a!12 (bvmul #x0000000000000004
                   (concat #x000000000
                           (bvmul ((_ extract 27 0) abi_word_1)
                                  ((_ extract 27 0) abi_word_4)))))
      (a!16 (ite false
                 #x0000000000000000
                 (ite false
                      #x0000000000000000
                      (ite false
                           #x0000000000000000
                           (ite false #x0000000000000000 #x0000000000000000)))))
      (a!18 (or (not (= ((_ extract 63 57) abi_word_0) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_0))))
      (a!19 (or (not (= ((_ extract 63 57) abi_word_1) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_1))))
      (a!20 (or (not (= ((_ extract 63 57) abi_word_2) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_2))))
      (a!21 (or (not (= ((_ extract 63 57) abi_word_3) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_3))))
      (a!22 (or (not (= ((_ extract 63 57) abi_word_4) #b0000000))
                (bvule #b100000000000000000000000000000000000000000000000000000000
                       ((_ extract 56 0) abi_word_4))))
      (a!25 (ite false
                 initial_caller_bytes
                 (ite false
                      initial_caller_bytes
                      (ite false
                           initial_caller_bytes
                           (ite false initial_caller_bytes initial_caller_bytes))))))
(let ((a!9 (concat #x0000000
                   ((_ extract 63 28) (bvadd (concat #x0000000 a!7) a!8))))
      (a!11 (concat #x000000000
                    (bvadd a!10
                           (bvmul ((_ extract 27 0) abi_word_4)
                                  ((_ extract 55 28) abi_word_1))
                           (bvmul ((_ extract 27 0) abi_word_1)
                                  ((_ extract 55 28) abi_word_4)))))
      (a!23 (bvor (ite (or (not a!18) (= abi_word_0 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!19) (= abi_word_1 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!20) (= abi_word_2 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!21) (= abi_word_3 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!22) (= abi_word_4 #x0100000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!26 (ite true
                 initial_caller_bytes
                 (ite false
                      initial_caller_bytes
                      (ite false
                           initial_caller_bytes
                           (ite false initial_caller_bytes a!25))))))
(let ((a!13 (concat #x00000000000000
                    ((_ extract 63 56)
                      (bvadd (bvmul #x0000000040000000 a!11) a!12))))
      (a!27 (ite (not (= (bvnot a!23) #x0000000000000000))
                 initial_caller_bytes
                 (ite (= (bvnot a!23) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes))))
(let ((a!14 (bvadd (bvmul #x0000000000000010 abi_word_0)
                   (bvmul #x0000000000000003 abi_word_2)
                   (bvmul #x0000000000000009 abi_word_3)
                   (bvmul #x0000000000000004
                          (concat #x0000000 ((_ extract 63 28) abi_word_1))
                          (concat #x0000000 ((_ extract 63 28) abi_word_4)))
                   (bvmul #x0000000000000004
                          (concat #x0000000 ((_ extract 63 28) a!6)))
                   (bvmul #x0000000000000004 a!9)
                   a!13)))
(let ((a!15 (ite (= (bvnot (bvor a!1 a!2 a!3 a!4 a!5)) #x0000000000000000)
                 #xffffffffffffffff
                 (concat #b00000 ((_ extract 63 5) a!14))))
      (a!24 (ite (not (= (bvnot a!23) #x0000000000000000))
                 (concat #b00000 ((_ extract 63 5) a!14))
                 (ite (= (bvnot a!23) #x0000000000000000)
                      #xffffffffffffffff
                      #x0000000000000000))))
(let ((a!17 (ite true
                 a!15
                 (ite false
                      #x0000000000000000
                      (ite false
                           #x0000000000000000
                           (ite false #x0000000000000000 a!16))))))
  (or (distinct (or false false false false false false false false) (or false))
      (and (not (or false false false false false false false false))
           (distinct a!17 a!24))
      (distinct a!26 a!27)))))))))

(check-sat)
