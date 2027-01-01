(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffd8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (or (not (= ((_ extract 63 28) abi_word_0) #x000000000))
               (bvule #x8000000 ((_ extract 27 0) abi_word_0))))
      (a!3 (or (not (= ((_ extract 63 29) abi_word_2)
                       #b00000000000000000000000000000000000))
               (bvule #b10000000000000000000000000000
                      ((_ extract 28 0) abi_word_2))))
      (a!4 (not (= ((_ extract 63 28) (bvadd abi_word_0 abi_word_2))
                   #x000000000)))
      (a!8 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                        (bvadd initial_rsp #x0000000000000008))
                     (= native_register_3 native_register_3)
                     (= native_register_5 native_register_5)
                     (= native_register_12 native_register_12)
                     (= native_register_13 native_register_13)
                     (= native_register_14 native_register_14)
                     (= native_register_15 native_register_15))))
      (a!11 (= ((_ extract 63 28)
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        (bvmul #xffffffffffffffff abi_word_2)))
               #x000000000))
      (a!12 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!16 (not (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))))
      (a!17 (= ((_ extract 63 28)
                 (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
               #x000000000))
      (a!18 (bvule #x8000000
                   (bvadd ((_ extract 27 0) abi_word_0)
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!22 (= ((_ extract 63 28)
                 (bvadd (bvmul #xffffffffffffffff abi_word_0) abi_word_2))
               #x000000000))
      (a!23 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          ((_ extract 27 0) abi_word_2))))
      (a!28 (not (= ((_ extract 63 28) (bvmul #xffffffffffffffff abi_word_0))
                    #x000000000))))
(let ((a!5 (or a!4
               (bvule #x8000000
                      (bvadd ((_ extract 27 0) abi_word_0)
                             ((_ extract 27 0) abi_word_2)))))
      (a!13 (or (not (or (not a!11) a!12))
                (= abi_word_0
                   (bvadd #xfffffffff8000000
                          (bvmul #xffffffffffffffff abi_word_2)))))
      (a!19 (or (not (or (not a!17) a!18))
                (= abi_word_0 (bvadd #x0000000008000000 abi_word_2))))
      (a!24 (or (not (or (not a!22) a!23))
                (= abi_word_2 (bvadd #x0000000008000000 abi_word_0))))
      (a!29 (or a!28
                (bvule #x8000000
                       (bvmul #xfffffff ((_ extract 27 0) abi_word_0))))))
(let ((a!6 (or (not a!5)
               (= abi_word_0
                  (bvadd #x0000000008000000
                         (bvmul #xffffffffffffffff abi_word_2)))))
      (a!14 (bvor (ite (or (not a!2) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!13 #xfffffffffffffffe #xffffffffffffffff)))
      (a!20 (bvor (ite (or (not a!2) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!19 #xfffffffffffffffe #xffffffffffffffff)))
      (a!25 (bvor (ite (or (not a!2) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!24 #xfffffffffffffffe #xffffffffffffffff)))
      (a!33 (bvor (ite (or (not a!29) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!13 #xfffffffffffffffe #xffffffffffffffff)))
      (a!35 (bvor (ite (or (not a!29) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!19 #xfffffffffffffffe #xffffffffffffffff)))
      (a!37 (bvor (ite (or (not a!29) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!24 #xfffffffffffffffe #xffffffffffffffff))))
(let ((a!7 (bvor (ite (or (not a!2) (= abi_word_0 #x0000000008000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 7 0) abi_word_1) #x00)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_1 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite a!6 #xfffffffffffffffe #xffffffffffffffff)))
      (a!15 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!14) #x0000000000000000))
                 a!8))
      (a!21 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 a!16
                 (not (= (bvnot a!20) #x0000000000000000))
                 a!8))
      (a!26 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!25) #x0000000000000000)
                 a!8))
      (a!27 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!25) #x0000000000000000))
                 a!8))
      (a!30 (bvor (ite (or (not a!29) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!3) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!6 #xfffffffffffffffe #xffffffffffffffff)))
      (a!34 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!33) #x0000000000000000))
                 a!8))
      (a!36 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 a!16
                 (not (= (bvnot a!35) #x0000000000000000))
                 a!8))
      (a!38 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!37) #x0000000000000000)
                 a!8))
      (a!39 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!37) #x0000000000000000))
                 a!8)))
(let ((a!9 (and (not (bvule #x8000000000000000 abi_word_0))
                (not (bvule #x8000000000000000 abi_word_1))
                (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                (= (bvnot a!7) #x0000000000000000)
                a!8))
      (a!10 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (not (= (bvnot a!7) #x0000000000000000))
                 a!8))
      (a!31 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (= (bvnot a!30) #x0000000000000000)
                 a!8))
      (a!32 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (not (= (bvnot a!30) #x0000000000000000))
                 a!8)))
  (or a!1
      a!9
      a!10
      (and (not (bvule #x8000000000000000 abi_word_0))
           (not (bvule #x8000000000000000 abi_word_1))
           (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
           (= (bvnot a!14) #x0000000000000000)
           a!8)
      a!15
      (and (not (bvule #x8000000000000000 abi_word_0))
           (bvule #x8000000000000000 abi_word_1)
           a!16
           (= (bvnot a!20) #x0000000000000000)
           a!8)
      a!21
      a!26
      a!27
      a!31
      a!32
      (and (bvule #x8000000000000000 abi_word_0)
           (not (bvule #x8000000000000000 abi_word_1))
           (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
           (= (bvnot a!33) #x0000000000000000)
           a!8)
      a!34
      (and (bvule #x8000000000000000 abi_word_0)
           (bvule #x8000000000000000 abi_word_1)
           a!16
           (= (bvnot a!35) #x0000000000000000)
           a!8)
      a!36
      a!38
      a!39
      false)))))))

(check-sat)
