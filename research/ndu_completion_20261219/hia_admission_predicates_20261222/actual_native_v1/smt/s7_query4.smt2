(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvor (ite (= abi_word_0 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 32) abi_word_0) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (bvule abi_word_1 abi_word_0)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (bvule abi_word_2 abi_word_0)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (bvule abi_word_3 abi_word_0)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!4 (or (not (= ((_ extract 63 10) abi_word_0)
                       #b000000000000000000000000000000000000000000000000000000))
               (bvule #b1111011010 ((_ extract 9 0) abi_word_0))))
      (a!11 (not (bvule (bvmul #x000000000000000e abi_word_2)
                        (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0))))
      (a!14 (or (not (= ((_ extract 63 32) abi_word_0) #x00000000))
                (= ((_ extract 31 0) abi_word_0) #xffffffff)))
      (a!15 (ite (or (not (bvule abi_word_0 abi_word_1))
                     (= abi_word_1 abi_word_0))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!16 (ite (or (not (bvule abi_word_0 abi_word_2))
                     (= abi_word_2 abi_word_0))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!17 (ite (or (not (bvule abi_word_0 abi_word_3))
                     (= abi_word_3 abi_word_0))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!19 (= abi_word_1
               (bvadd (bvmul #xffffffffffffffff abi_word_2)
                      (bvmul #xffffffffffffffff abi_word_3)
                      abi_word_0)))
      (a!30 (not (bvule (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0)
                        (bvmul #x0000000000000002 abi_word_1)))))
(let ((a!2 (and (not (= (bvnot a!1) #x0000000000000000))
                (not (bvule abi_word_1 (bvadd abi_word_1 abi_word_2)))))
      (a!3 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (not (bvule (bvadd abi_word_1 abi_word_2)
                            (bvadd abi_word_1 abi_word_2 abi_word_3)))))
      (a!5 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                a!4
                (not (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1)))))
      (a!6 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                a!4
                (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                (not (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2)))))
      (a!7 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                a!4
                (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                (not (bvule (bvmul #x0000000000000002 abi_word_2)
                            (bvmul #x0000000000000004 abi_word_2)))))
      (a!8 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                a!4
                (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                (bvule (bvmul #x0000000000000002 abi_word_2)
                       (bvmul #x0000000000000004 abi_word_2))
                (not (bvule (bvmul #x0000000000000004 abi_word_2)
                            (bvmul #x0000000000000008 abi_word_2)))))
      (a!9 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                a!4
                (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                (bvule (bvmul #x0000000000000002 abi_word_2)
                       (bvmul #x0000000000000004 abi_word_2))
                (bvule (bvmul #x0000000000000004 abi_word_2)
                       (bvmul #x0000000000000008 abi_word_2))
                (not (bvule (bvmul #x0000000000000008 abi_word_2)
                            (bvmul #x000000000000000c abi_word_2)))))
      (a!10 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (not (bvule (bvmul #x000000000000000c abi_word_2)
                             (bvmul #x000000000000000e abi_word_2)))))
      (a!12 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 a!11))
      (a!18 (bvor (ite (= abi_word_0 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!14) (= abi_word_0 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!15
                  a!16
                  a!17))
      (a!29 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 (bvule (bvmul #x000000000000000e abi_word_2)
                        (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0))
                 (bvule (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0)
                        (bvmul #x0000000000000002 abi_word_1))))
      (a!31 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 (bvule (bvmul #x000000000000000e abi_word_2)
                        (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0))
                 a!30))
      (a!32 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 (not a!4)))
      (a!33 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (not (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)))))
(let ((a!13 (or a!2 a!3 a!5 a!6 a!7 a!8 a!9 a!10 a!12 false))
      (a!20 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 a!11))
      (a!21 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (not (bvule (bvmul #x000000000000000c abi_word_2)
                             (bvmul #x000000000000000e abi_word_2)))))
      (a!22 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (not (bvule (bvmul #x0000000000000008 abi_word_2)
                             (bvmul #x000000000000000c abi_word_2)))))
      (a!23 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (not (bvule (bvmul #x0000000000000004 abi_word_2)
                             (bvmul #x0000000000000008 abi_word_2)))))
      (a!24 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (not (bvule (bvmul #x0000000000000002 abi_word_2)
                             (bvmul #x0000000000000004 abi_word_2)))))
      (a!25 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (not (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2)))))
      (a!26 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (not (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1)))))
      (a!27 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (not (bvule (bvadd abi_word_1 abi_word_2)
                             (bvadd abi_word_1 abi_word_2 abi_word_3)))))
      (a!28 (and (not (= (bvnot a!18) #x0000000000000000))
                 (not (bvule abi_word_1 (bvadd abi_word_1 abi_word_2)))))
      (a!34 (ite a!2
                 #x0000000000000000
                 (ite (= (bvnot a!1) #x0000000000000000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!38 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (not a!19)))
      (a!39 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 (not a!4)))
      (a!40 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 (bvule (bvmul #x000000000000000e abi_word_2)
                        (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0))
                 a!30))
      (a!41 (and (not (= (bvnot a!18) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!19
                 a!4
                 (bvule abi_word_1 (bvmul #x0000000000000002 abi_word_1))
                 (bvule abi_word_2 (bvmul #x0000000000000002 abi_word_2))
                 (bvule (bvmul #x0000000000000002 abi_word_2)
                        (bvmul #x0000000000000004 abi_word_2))
                 (bvule (bvmul #x0000000000000004 abi_word_2)
                        (bvmul #x0000000000000008 abi_word_2))
                 (bvule (bvmul #x0000000000000008 abi_word_2)
                        (bvmul #x000000000000000c abi_word_2))
                 (bvule (bvmul #x000000000000000c abi_word_2)
                        (bvmul #x000000000000000e abi_word_2))
                 (bvule (bvmul #x000000000000000e abi_word_2)
                        (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0))
                 (bvule (bvadd (bvmul #x000000000000000e abi_word_2) abi_word_0)
                        (bvmul #x0000000000000002 abi_word_1))))
      (a!46 (ite a!2
                 initial_caller_bytes
                 (ite (= (bvnot a!1) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes))))
(let ((a!35 (ite a!5
                 #x0000000000000000
                 (ite a!32
                      #x0000000000000003
                      (ite a!33
                           #x0000000000000002
                           (ite a!3 #x0000000000000000 a!34)))))
      (a!42 (ite a!21
                 #x0000000000000000
                 (ite a!20
                      #x0000000000000000
                      (ite a!40
                           #x0000000000000004
                           (ite a!41 #x0000000000000000 #x0000000000000000)))))
      (a!47 (ite a!5
                 initial_caller_bytes
                 (ite a!32
                      initial_caller_bytes
                      (ite a!33
                           initial_caller_bytes
                           (ite a!3 initial_caller_bytes a!46)))))
      (a!50 (ite a!21
                 initial_caller_bytes
                 (ite a!20
                      initial_caller_bytes
                      (ite a!40
                           initial_caller_bytes
                           (ite a!41 initial_caller_bytes initial_caller_bytes))))))
(let ((a!36 (ite a!9
                 #x0000000000000000
                 (ite a!8
                      #x0000000000000000
                      (ite a!7
                           #x0000000000000000
                           (ite a!6 #x0000000000000000 a!35)))))
      (a!43 (ite a!25
                 #x0000000000000000
                 (ite a!24
                      #x0000000000000000
                      (ite a!23
                           #x0000000000000000
                           (ite a!22 #x0000000000000000 a!42)))))
      (a!48 (ite a!9
                 initial_caller_bytes
                 (ite a!8
                      initial_caller_bytes
                      (ite a!7
                           initial_caller_bytes
                           (ite a!6 initial_caller_bytes a!47)))))
      (a!51 (ite a!25
                 initial_caller_bytes
                 (ite a!24
                      initial_caller_bytes
                      (ite a!23
                           initial_caller_bytes
                           (ite a!22 initial_caller_bytes a!50))))))
(let ((a!37 (ite a!29
                 #x0000000000000000
                 (ite a!31
                      #x0000000000000004
                      (ite a!12
                           #x0000000000000000
                           (ite a!10 #x0000000000000000 a!36)))))
      (a!44 (ite a!27
                 #x0000000000000000
                 (ite a!38
                      #x0000000000000002
                      (ite a!39
                           #x0000000000000003
                           (ite a!26 #x0000000000000000 a!43)))))
      (a!49 (ite a!29
                 initial_caller_bytes
                 (ite a!31
                      initial_caller_bytes
                      (ite a!12
                           initial_caller_bytes
                           (ite a!10 initial_caller_bytes a!48)))))
      (a!52 (ite a!27
                 initial_caller_bytes
                 (ite a!38
                      initial_caller_bytes
                      (ite a!39
                           initial_caller_bytes
                           (ite a!26 initial_caller_bytes a!51))))))
(let ((a!45 (distinct a!37
                      (ite (= (bvnot a!18) #x0000000000000000)
                           #x0000000000000001
                           (ite a!28 #x0000000000000000 a!44))))
      (a!53 (distinct a!49
                      (ite (= (bvnot a!18) #x0000000000000000)
                           initial_caller_bytes
                           (ite a!28 initial_caller_bytes a!52)))))
  (or (distinct a!13 (or a!20 a!21 a!22 a!23 a!24 a!25 a!26 a!27 a!28 false))
      (and (not a!13) a!45)
      a!53)))))))))

(check-sat)
