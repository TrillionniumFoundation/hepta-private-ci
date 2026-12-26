(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 53) abi_word_0) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_0)
                            #b10000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!2 (ite (and (= ((_ extract 63 53) abi_word_1) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_1)
                            #b10000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (ite (and (= ((_ extract 63 53) abi_word_2) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_2)
                            #b10000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!4 (ite (and (= ((_ extract 63 53) abi_word_3) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_3)
                            #b10000000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (ite (and (= ((_ extract 63 53) abi_word_0) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_0)
                            #b10000000000000000000000000000000000000000000000000000))
                abi_word_0
                #x0000000000000000))
      (a!6 (ite (and (= ((_ extract 63 53) abi_word_1) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_1)
                            #b10000000000000000000000000000000000000000000000000000))
                abi_word_1
                #x0000000000000000))
      (a!7 (ite (and (= ((_ extract 63 53) abi_word_2) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_2)
                            #b10000000000000000000000000000000000000000000000000000))
                abi_word_2
                #x0000000000000000))
      (a!8 (ite (and (= ((_ extract 63 53) abi_word_3) #b00000000000)
                     (bvule ((_ extract 52 0) abi_word_3)
                            #b10000000000000000000000000000000000000000000000000000))
                abi_word_3
                #x0000000000000000))
      (a!11 (or (not (= ((_ extract 63 53) abi_word_0) #b00000000000))
                (bvule #b10000000000000000000000000000000000000000000000000000
                       ((_ extract 52 0) abi_word_0))))
      (a!12 (or (not (= ((_ extract 63 53) abi_word_1) #b00000000000))
                (bvule #b10000000000000000000000000000000000000000000000000000
                       ((_ extract 52 0) abi_word_1))))
      (a!13 (or (not (= ((_ extract 63 53) abi_word_2) #b00000000000))
                (bvule #b10000000000000000000000000000000000000000000000000000
                       ((_ extract 52 0) abi_word_2))))
      (a!14 (or (not (= ((_ extract 63 53) abi_word_3) #b00000000000))
                (bvule #b10000000000000000000000000000000000000000000000000000
                       ((_ extract 52 0) abi_word_3))))
      (a!15 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!19 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!23 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!27 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!31 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!35 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!39 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!46 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!50 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!54 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!61 (ite (= abi_word_2
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff)))
(let ((a!9 (ite (= a!5
                   (bvadd #x0010000000000000
                          (bvmul #xffffffffffffffff a!6)
                          (bvmul #xffffffffffffffff a!7)
                          (bvmul #xffffffffffffffff a!8)))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!16 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!15))
      (a!20 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!19))
      (a!24 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!23))
      (a!28 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!27))
      (a!32 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!31))
      (a!36 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!35))
      (a!40 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!39))
      (a!43 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_0 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!47 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!46))
      (a!51 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!50))
      (a!55 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!54))
      (a!58 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!62 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!61))
      (a!65 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_2 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!68 (bvor (ite (or (not a!11) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!13) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_3 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!71 (and (not (or (not a!11) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000))))))
(let ((a!10 (ite (= (bvnot (bvor a!1 a!2 a!3 a!4 a!9)) #x0000000000000000)
                 #x0000000000000000
                 #x0000000000000001))
      (a!17 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!16) #x0000000000000000))))
      (a!18 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!16) #x0000000000000000)))
      (a!21 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!22 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!20) #x0000000000000000)))
      (a!25 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!24) #x0000000000000000))))
      (a!26 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!24) #x0000000000000000)))
      (a!29 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!28) #x0000000000000000))))
      (a!30 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (or (not a!12) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!28) #x0000000000000000)))
      (a!33 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!32) #x0000000000000000))))
      (a!34 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!32) #x0000000000000000)))
      (a!37 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!36) #x0000000000000000))))
      (a!38 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (or (not a!13) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!36) #x0000000000000000)))
      (a!41 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!40) #x0000000000000000))))
      (a!42 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (or (not a!14) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!40) #x0000000000000000)))
      (a!44 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!13) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!14) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!43) #x0000000000000000))))
      (a!45 (and (or (not a!11) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!12) (= abi_word_1 #x0010000000000000)))
