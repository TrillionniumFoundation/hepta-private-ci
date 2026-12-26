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
