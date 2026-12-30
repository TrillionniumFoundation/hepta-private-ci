(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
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
      (a!6 (or (not (= ((_ extract 63 32) abi_word_0) #x00000000))
               (= ((_ extract 31 0) abi_word_0) #xffffffff)))
      (a!7 (or (not (= ((_ extract 63 32) abi_word_1) #x00000000))
               (= ((_ extract 31 0) abi_word_1) #xffffffff)))
      (a!8 (or (not (= ((_ extract 63 32) abi_word_2) #x00000000))
               (= ((_ extract 31 0) abi_word_2) #xffffffff)))
      (a!9 (or (not (= ((_ extract 63 32) abi_word_3) #x00000000))
               (= ((_ extract 31 0) abi_word_3) #xffffffff)))
      (a!11 (or (not (bvule (bvmul abi_word_1 abi_word_2)
                            (bvmul abi_word_0 abi_word_3)))
                (= (bvmul abi_word_0 abi_word_3) (bvmul abi_word_1 abi_word_2)))))
(let ((a!3 (and a!1 (not (= (bvnot a!2) #x0000000000000000))))
      (a!4 (ite (and a!1 (= (bvnot a!2) #x0000000000000000))
                #x0000000000000003
                #x0000000000000000))
      (a!10 (bvor (ite (or (not a!6) (= abi_word_0 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!7) (= abi_word_1 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!8) (= abi_word_2 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!9) (= abi_word_3 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!17 (ite (and a!1 (= (bvnot a!2) #x0000000000000000))
                 initial_caller_bytes
                 initial_caller_bytes)))
(let ((a!5 (ite a!3
                (ite (bvule (bvmul abi_word_0 abi_word_3)
                            (bvmul abi_word_1 abi_word_2))
                     #x0000000000000001
                     #x0000000000000000)
                a!4))
      (a!12 (and a!1 (not (= (bvnot a!10) #x0000000000000000)) a!11))
      (a!13 (and a!1 (not (= (bvnot a!10) #x0000000000000000)) (not a!11))))
(let ((a!14 (ite a!12
                 #x0000000000000001
                 (ite a!13
                      #x0000000000000000
                      (ite (not a!1) #x0000000000000002 #x0000000000000000))))
      (a!18 (ite a!12
                 initial_caller_bytes
                 (ite a!13
                      initial_caller_bytes
                      (ite (not a!1) initial_caller_bytes initial_caller_bytes)))))
(let ((a!15 (ite (and a!1 (= (bvnot a!10) #x0000000000000000))
                 #x0000000000000003
                 a!14))
      (a!19 (ite (and a!1 (= (bvnot a!10) #x0000000000000000))
                 initial_caller_bytes
                 a!18)))
(let ((a!16 (and (not (or false))
                 (distinct (ite (not a!1) #x0000000000000002 a!5) a!15))))
  (or (distinct (or false) (or false))
      a!16
      (distinct (ite (not a!1)
                     initial_caller_bytes
                     (ite a!3 initial_caller_bytes a!17))
                a!19)))))))))

(check-sat)
