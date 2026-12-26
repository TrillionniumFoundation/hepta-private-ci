(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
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
      (a!2 (or (not (= ((_ extract 63 53) abi_word_0) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_0))))
      (a!3 (or (not (= ((_ extract 63 53) abi_word_1) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_1))))
      (a!4 (or (not (= ((_ extract 63 53) abi_word_2) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_2))))
      (a!5 (or (not (= ((_ extract 63 53) abi_word_3) #b00000000000))
               (bvule #b10000000000000000000000000000000000000000000000000000
                      ((_ extract 52 0) abi_word_3))))
      (a!6 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                        (bvadd initial_rsp #x0000000000000008))
                     (= native_register_3 native_register_3)
                     (= native_register_5 native_register_5)
                     (= native_register_12 native_register_12)
                     (= native_register_13 native_register_13)
                     (= native_register_14 native_register_14)
                     (= native_register_15 native_register_15))))
      (a!14 (ite (= abi_word_2
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!21 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!25 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!29 (ite (= abi_word_1
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!36 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!40 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!44 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!48 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!52 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!56 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)))
                 #xfffffffffffffffe
                 #xffffffffffffffff))
      (a!60 (ite (= abi_word_0
                    (bvadd #x0010000000000000
                           (bvmul #xffffffffffffffff abi_word_1)
                           (bvmul #xffffffffffffffff abi_word_2)
                           (bvmul #xffffffffffffffff abi_word_3)))
                 #xfffffffffffffffe
                 #xffffffffffffffff)))
(let ((a!7 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                a!6))
      (a!8 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_3 #x0010000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!11 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_2 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!15 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!14))
      (a!18 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!22 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!21))
      (a!26 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!25))
      (a!30 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!29))
      (a!33 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_0 #x0010000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!37 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!36))
      (a!41 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!40))
      (a!45 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!44))
      (a!49 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!48))
      (a!53 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!52))
      (a!57 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!56))
      (a!61 (bvor (ite (or (not a!2) (= abi_word_0 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_2 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!5) (= abi_word_3 #x0010000000000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!60)))
(let ((a!9 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                (or (not a!5) (= abi_word_3 #x0010000000000000))
                (= (bvnot a!8) #x0000000000000000)
                a!6))
      (a!10 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!8) #x0000000000000000))
                 a!6))
      (a!12 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!11) #x0000000000000000)
                 a!6))
      (a!13 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!11) #x0000000000000000))
                 a!6))
      (a!16 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!15) #x0000000000000000)
                 a!6))
      (a!17 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!15) #x0000000000000000))
                 a!6))
      (a!19 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!18) #x0000000000000000)
                 a!6))
      (a!20 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!18) #x0000000000000000))
                 a!6))
      (a!23 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!22) #x0000000000000000)
                 a!6))
      (a!24 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!22) #x0000000000000000))
                 a!6))
      (a!27 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!26) #x0000000000000000)
                 a!6))
      (a!28 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!26) #x0000000000000000))
                 a!6))
      (a!31 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!30) #x0000000000000000)
                 a!6))
      (a!32 (and (not (or (not a!2) (= abi_word_0 #x0010000000000000)))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!30) #x0000000000000000))
                 a!6))
      (a!34 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!33) #x0000000000000000)
                 a!6))
      (a!35 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!33) #x0000000000000000))
                 a!6))
      (a!38 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!37) #x0000000000000000)
                 a!6))
      (a!39 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!37) #x0000000000000000))
                 a!6))
      (a!42 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!41) #x0000000000000000)
                 a!6))
      (a!43 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!41) #x0000000000000000))
                 a!6))
      (a!46 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!45) #x0000000000000000)
                 a!6))
      (a!47 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (not (or (not a!3) (= abi_word_1 #x0010000000000000)))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!45) #x0000000000000000))
                 a!6))
      (a!50 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!49) #x0000000000000000)
                 a!6))
      (a!51 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!49) #x0000000000000000))
                 a!6))
      (a!54 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (= (bvnot a!53) #x0000000000000000)
                 a!6))
      (a!55 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (not (or (not a!4) (= abi_word_2 #x0010000000000000)))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!53) #x0000000000000000))
                 a!6))
      (a!58 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (= (bvnot a!57) #x0000000000000000)
                 a!6))
      (a!59 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (not (or (not a!5) (= abi_word_3 #x0010000000000000)))
                 (not (= (bvnot a!57) #x0000000000000000))
                 a!6))
      (a!62 (and (or (not a!2) (= abi_word_0 #x0010000000000000))
                 (or (not a!3) (= abi_word_1 #x0010000000000000))
                 (or (not a!4) (= abi_word_2 #x0010000000000000))
                 (or (not a!5) (= abi_word_3 #x0010000000000000))
                 (not (= (bvnot a!61) #x0000000000000000))
                 a!6)))
  (or a!1
      a!7
      a!9
      a!10
      a!12
      a!13
      a!16
      a!17
      a!19
      a!20
      a!23
      a!24
      a!27
      a!28
      a!31
      a!32
      a!34
      a!35
      a!38
      a!39
      a!42
      a!43
      a!46
      a!47
      a!50
      a!51
      a!54
      a!55
      a!58
      a!59
      (and (or (not a!2) (= abi_word_0 #x0010000000000000))
           (or (not a!3) (= abi_word_1 #x0010000000000000))
           (or (not a!4) (= abi_word_2 #x0010000000000000))
           (or (not a!5) (= abi_word_3 #x0010000000000000))
           (= (bvnot a!61) #x0000000000000000)
           a!6)
      a!62
      false)))))

(check-sat)
