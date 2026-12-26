(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd (bvmul #x0000000000000002
                         (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))))
      (a!5 (or (not (= ((_ extract 7 1) abi_word_2) #b0000000))
               (= ((_ extract 0 0) abi_word_2) #b1)))
      (a!7 (bvule #xc
                  (bvadd (bvmul #x2 ((_ extract 3 0) abi_word_0))
                         ((_ extract 3 0) abi_word_1))))
      (a!9 (bvadd #x000000000000000c
                  (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!13 (bvule #b110
                   (bvadd (bvmul #b010 ((_ extract 2 0) abi_word_0))
                          ((_ extract 2 0) abi_word_1))))
      (a!15 (bvadd #x0000000000000006
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1))))))
(let ((a!2 (bvule a!1
                  (ite (= ((_ extract 7 0) abi_word_2) #x00)
                       #x000000000000000c
                       #x0000000000000006)))
      (a!6 (ite (or (not a!5) (= ((_ extract 7 0) abi_word_2) #x01))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!8 (or (not (= ((_ extract 63 4) a!1) #x000000000000000)) a!7))
      (a!10 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!9))
      (a!14 (or (not (= ((_ extract 63 3) a!1)
                        #b0000000000000000000000000000000000000000000000000000000000000))
                a!13))
      (a!16 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!15)))
(let ((a!3 (bvor (ite (= ((_ extract 7 1) abi_word_2) #b0000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite a!2 #xfffffffffffffffe #xffffffffffffffff)))
      (a!11 (bvor a!6
                  (ite (or (not a!8) a!10)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!17 (bvor a!6
                  (ite (or (not a!14) a!16)
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!4 (ite true
                (ite (= (bvnot a!3) #x0000000000000000)
                     #x0000000000000000
                     #x0000000000000001)
                #x0000000000000000))
      (a!12 (and (= ((_ extract 7 0) abi_word_2) #x00)
                 (not (= (bvnot a!11) #x0000000000000000))))
      (a!18 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                 (not (= (bvnot a!17) #x0000000000000000))))
      (a!19 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                 (= (bvnot a!17) #x0000000000000000))))
(let ((a!20 (ite (and (= ((_ extract 7 0) abi_word_2) #x00)
                      (= (bvnot a!11) #x0000000000000000))
                 #x0000000000000000
                 (ite a!18
                      #x0000000000000001
                      (ite a!19 #x0000000000000000 #x0000000000000000))))
      (a!21 (ite (and (= ((_ extract 7 0) abi_word_2) #x00)
                      (= (bvnot a!11) #x0000000000000000))
                 initial_caller_bytes
                 (ite a!18
                      initial_caller_bytes
                      (ite a!19 initial_caller_bytes initial_caller_bytes)))))
  (or (distinct (or false) (or false))
      (and (not (or false)) (distinct a!4 (ite a!12 #x0000000000000001 a!20)))
      (distinct (ite true initial_caller_bytes initial_caller_bytes)
                (ite a!12 initial_caller_bytes a!21)))))))))

(check-sat)
