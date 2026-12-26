(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (or (not (= ((_ extract 63 53) abi_word_0) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_0))))
      (a!2 (or (not (= ((_ extract 63 53) abi_word_1) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_1))))
      (a!3 (or (not (= ((_ extract 63 53) abi_word_2) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_2))))
      (a!4 (or (not (= ((_ extract 63 53) abi_word_3) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_3))))
      (a!12 (ite (= abi_word_2
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!19 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!23 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!27 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!34 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!38 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!42 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!46 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!50 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!54 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!58 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff)))
(let ((a!5 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                (not (or (not a!4) (= abi_word_3 #x0010000000000000)))))
      (a!6 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_3 #x0010000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!9 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_2 #x0010000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!13 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!12))
      (a!16 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!20 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!19))
      (a!24 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!23))
      (a!28 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!27))
      (a!31 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_0 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!35 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!34))
      (a!39 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!38))
      (a!43 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!42))
      (a!47 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!46))
      (a!51 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!50))
      (a!55 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!54))
      (a!59 (bvor (ite (or (not a!1) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!2) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!58)))
(let ((a!7 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                (or (not a!4) (= abi_word_3 #x0010000000000000))
                (= (bvnot a!6) #x0000000000000000)))
      (a!8 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                (or (not a!4) (= abi_word_3 #x0010000000000000))
                (not (= (bvnot a!6) #x0000000000000000))))
      (a!10 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!9) #x0000000000000000)))
      (a!11 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!9) #x0000000000000000))))
      (a!14 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!13) #x0000000000000000)))
      (a!15 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!13) #x0000000000000000))))
      (a!17 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!16) #x0000000000000000)))
      (a!18 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!16) #x0000000000000000))))
      (a!21 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!20) #x0000000000000000)))
      (a!22 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!25 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!24) #x0000000000000000)))
      (a!26 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!24) #x0000000000000000))))
      (a!29 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!28) #x0000000000000000)))
      (a!30 (and (not (or (not a!1) (= abi_word_0 #x0010000000000000)))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!28) #x0000000000000000))))
      (a!32 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!31) #x0000000000000000)))
      (a!33 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!31) #x0000000000000000))))
      (a!36 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!35) #x0000000000000000)))
      (a!37 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!35) #x0000000000000000))))
      (a!40 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!39) #x0000000000000000)))
      (a!41 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!39) #x0000000000000000))))
      (a!44 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!43) #x0000000000000000)))
      (a!45 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!2) (= abi_word_1 #x0010000000000000)))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!43) #x0000000000000000))))
      (a!48 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!47) #x0000000000000000)))
      (a!49 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!47) #x0000000000000000))))
      (a!52 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!51) #x0000000000000000)))
      (a!53 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_2 #x0010000000000000)))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!51) #x0000000000000000))))
      (a!56 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!55) #x0000000000000000)))
      (a!57 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!55) #x0000000000000000))))
      (a!60 (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                 (or (not a!2) (= abi_word_1 #x0010000000000000))
                 (or (not a!3) (= abi_word_2 #x0010000000000000))
                 (or (not a!4) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!59) #x0000000000000000)))))
(let ((a!61 (or a!5
                a!7
                a!8
                a!10
                a!11
                a!14
                a!15
                a!17
                a!18
                a!21
                a!22
                a!25
                a!26
                a!29
                a!30
                a!32
                a!33
                a!36
                a!37
                a!40
                a!41
                a!44
                a!45
                a!48
                a!49
                a!52
                a!53
                a!56
                a!57
                (and (or (not a!1) (= abi_word_0 #x0010000000000000))
                     (or (not a!2) (= abi_word_1 #x0010000000000000))
                     (or (not a!3) (= abi_word_2 #x0010000000000000))
                     (or (not a!4) (= abi_word_3 #x0010000000000000))
                     (= (bvnot a!59) #x0000000000000000))
                a!60)))
  (or (not (or true)) (not a!61)))))))

(check-sat)
