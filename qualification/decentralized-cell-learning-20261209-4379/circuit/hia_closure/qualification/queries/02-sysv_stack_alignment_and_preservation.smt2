(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffd8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (or (not (= ((_ extract 7 1) abi_word_2) #b0000000))
               (= ((_ extract 0 0) abi_word_2) #b1)))
      (a!4 (bvadd (bvmul #x0000000000000002
                         (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))))
      (a!5 (bvule #b110
                  (bvadd (bvmul #b010 ((_ extract 2 0) abi_word_0))
                         ((_ extract 2 0) abi_word_1))))
      (a!7 (bvadd #x0000000000000006
                  (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!10 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                         (bvadd initial_rsp #x0000000000000008))
                      (= native_register_3 native_register_3)
                      (= native_register_5 native_register_5)
                      (= native_register_12 native_register_12)
                      (= native_register_13 native_register_13)
                      (= native_register_14 native_register_14)
                      (= native_register_15 native_register_15))))
      (a!13 (bvule #xc
                   (bvadd (bvmul #x2 ((_ extract 3 0) abi_word_0))
                          ((_ extract 3 0) abi_word_1))))
      (a!15 (bvadd #x000000000000000c
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1))))))
(let ((a!3 (ite (or (not a!2) (= ((_ extract 7 0) abi_word_2) #x01))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!6 (or (not (= ((_ extract 63 3) a!4)
                       #b0000000000000000000000000000000000000000000000000000000000000))
               a!5))
      (a!8 (= (bvmul #x0000000000000002
                     (concat #x00000000 ((_ extract 31 0) abi_word_0)))
              a!7))
      (a!14 (or (not (= ((_ extract 63 4) a!4) #x000000000000000)) a!13))
      (a!16 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!15)))
(let ((a!9 (bvor a!3
                 (ite (or (not a!6) a!8) #xfffffffffffffffe #xffffffffffffffff)))
      (a!17 (bvor a!3
                  (ite (or (not a!14) a!16)
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!11 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                 (= (bvnot a!9) #x0000000000000000)
                 a!10))
      (a!12 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                 (not (= (bvnot a!9) #x0000000000000000))
                 a!10))
      (a!18 (and (= ((_ extract 7 0) abi_word_2) #x00)
                 (not (= (bvnot a!17) #x0000000000000000))
                 a!10)))
  (or a!1
      a!11
      a!12
      (and (= ((_ extract 7 0) abi_word_2) #x00)
           (= (bvnot a!17) #x0000000000000000)
           a!10)
      a!18
      false))))))

(check-sat)
