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
      (a!2 (or (not (= ((_ extract 63 9) abi_word_0)
                       #b0000000000000000000000000000000000000000000000000000000))
               (bvule #b100000000 ((_ extract 8 0) abi_word_0))))
      (a!3 (or (not (= ((_ extract 63 9) abi_word_1)
                       #b0000000000000000000000000000000000000000000000000000000))
               (bvule #b100000000 ((_ extract 8 0) abi_word_1))))
      (a!4 (or (not (= ((_ extract 63 16) abi_word_2) #x000000000000))
               (= ((_ extract 15 0) abi_word_2) #xffff)))
      (a!5 (or (not (= ((_ extract 63 9) abi_word_3)
                       #b0000000000000000000000000000000000000000000000000000000))
               (bvule #b100000000 ((_ extract 8 0) abi_word_3))))
      (a!6 (or (not (= ((_ extract 63 9) abi_word_4)
                       #b0000000000000000000000000000000000000000000000000000000))
               (bvule #b100000000 ((_ extract 8 0) abi_word_4))))
      (a!8 (or (not (= ((_ extract 63 1) abi_word_0)
                       #b000000000000000000000000000000000000000000000000000000000000000))
               (= ((_ extract 0 0) abi_word_0) #b1)))
      (a!9 (= ((_ extract 127 64)
                (bvmul (concat #x0000000000000000 abi_word_1)
                       (concat #x0000000000000000 abi_word_1)))
              #x0000000000000000))
      (a!10 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0))
                     (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0)))))
      (a!11 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_3)
                        (concat #x0000000000000000 abi_word_3)))
               #x0000000000000000))
      (a!12 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_2)
                        (concat #x0000000000000000 abi_word_2)))
               #x0000000000000000))
      (a!13 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_0)
                        (concat #x0000000000000000 abi_word_0)))
               #x0000000000000000))
      (a!14 (bvmul (concat #x0000000000000000 (bvmul abi_word_1 abi_word_1))
                   (concat #x0000000000000000
                           (bvmul (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!15 (bvmul (concat #x0000000000000000 (bvmul abi_word_3 abi_word_3))
                   (concat #x0000000000000000
                           (bvmul abi_word_1
                                  abi_word_1
                                  (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!16 (bvmul (concat #x0000000000000000 abi_word_4)
                   (concat #x0000000000000000
                           (bvmul abi_word_1
                                  abi_word_1
                                  abi_word_3
                                  abi_word_3
                                  (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!17 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000 (bvmul abi_word_0 abi_word_0))
                     (concat #x0000000000000000 (bvmul abi_word_2 abi_word_2)))))
      (a!18 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000 abi_word_4)
                     (concat #x0000000000000000
                             (bvmul abi_word_0 abi_word_0 abi_word_2 abi_word_2)))))
      (a!19 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0))
                     (concat #x0000000000000000 (bvmul abi_word_2 abi_word_2)))))
      (a!20 (bvmul (concat #x0000000000000000 (bvmul abi_word_3 abi_word_3))
                   (concat #x0000000000000000
                           (bvmul abi_word_2
                                  abi_word_2
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!21 (bvadd (bvmul abi_word_0
                          abi_word_0
                          abi_word_2
                          abi_word_2
                          abi_word_4)
                   (bvmul abi_word_2
                          abi_word_2
                          abi_word_3
                          abi_word_3
                          (bvadd #xffffffffffffffff abi_word_0))))
      (a!22 (bvmul abi_word_1
                   abi_word_1
                   abi_word_3
                   abi_word_3
                   abi_word_4
                   (bvadd #xffffffffffffffff abi_word_0)
                   (bvadd #xffffffffffffffff abi_word_0)))
      (a!23 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                         (bvadd initial_rsp #x0000000000000008))
                      (= native_register_3 native_register_3)
                      (= native_register_5 native_register_5)
                      (= native_register_12 native_register_12)
                      (= native_register_13 native_register_13)
                      (= native_register_14 native_register_14)
                      (= native_register_15 native_register_15)))))
(let ((a!7 (bvor (ite (= abi_word_0 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (or (not a!2) (= abi_word_0 #x0000000000000100))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!3) (= abi_word_1 #x0000000000000100))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_2 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (or (not a!4) (= abi_word_2 #x000000000000ffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!5) (= abi_word_3 #x0000000000000100))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_4 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (or (not a!6) (= abi_word_4 #x0000000000000100))
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!25 (not (or (not (bvule a!21 a!22)) (= a!22 a!21)))))
(let ((a!24 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (= a!18 #x0000000000000000)
                 (= a!19 #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!21)
                 (or (not (bvule a!21 a!22)) (= a!22 a!21))
                 a!23))
      (a!26 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (= a!18 #x0000000000000000)
                 (= a!19 #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!21)
                 a!25
                 a!23))
      (a!27 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (= a!18 #x0000000000000000)
                 (= a!19 #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (not (bvule (bvmul abi_word_0
                                    abi_word_0
                                    abi_word_2
                                    abi_word_2
                                    abi_word_4)
                             a!21))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!28 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (= a!18 #x0000000000000000)
                 (= a!19 #x0000000000000000)
                 (not (= ((_ extract 127 64) a!20) #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!29 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (= a!18 #x0000000000000000)
                 (not (= a!19 #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!30 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (= a!17 #x0000000000000000)
                 (not (= a!18 #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!31 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (= ((_ extract 127 64) a!16) #x0000000000000000)
                 (not (= a!17 #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!32 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (= ((_ extract 127 64) a!15) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!16) #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!33 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (= ((_ extract 127 64) a!14) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!15) #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!34 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 a!13
                 (not (= ((_ extract 127 64) a!14) #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!35 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 a!12
                 (not a!13)
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!36 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 a!11
                 (not a!12)
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!37 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (= a!10 #x0000000000000000)
                 (not a!11)
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!38 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 a!9
                 (not (= a!10 #x0000000000000000))
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!39 (and (not (= (bvnot a!7) #x0000000000000000))
                 a!8
                 (not a!9)
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000)))
      (a!40 (and (not (= (bvnot a!7) #x0000000000000000))
                 (not a!8)
                 (distinct (bvand (bvadd #xfffffffffffffdd8 initial_rsp)
                                  #x000000000000000f)
                           #x0000000000000000))))
  (or a!1
      a!24
      a!26
      a!27
      a!28
      a!29
      a!30
      a!31
      a!32
      a!33
      a!34
      a!35
      a!36
      a!37
      a!38
      a!39
      a!40
      (and (= (bvnot a!7) #x0000000000000000) a!23)
      false)))))

(check-sat)
