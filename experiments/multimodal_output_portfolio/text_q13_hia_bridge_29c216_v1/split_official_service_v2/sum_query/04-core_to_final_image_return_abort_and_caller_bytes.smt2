(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd (ite (= ((_ extract 0 0) abi_word_4) #b0)
                       abi_word_0
                       (bvmul #xffffffffffffffff abi_word_0))
                  (ite (= ((_ extract 1 1) abi_word_4) #b0)
                       abi_word_1
                       (bvmul #xffffffffffffffff abi_word_1))
                  (ite (= ((_ extract 2 2) abi_word_4) #b0)
                       abi_word_2
                       (bvmul #xffffffffffffffff abi_word_2))
                  (ite (= ((_ extract 3 3) abi_word_4) #b0)
                       abi_word_3
                       (bvmul #xffffffffffffffff abi_word_3))))
      (a!2 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (not (= ((_ extract 1 1) abi_word_4) #b0))
                (not (= ((_ extract 2 2) abi_word_4) #b0))
                (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!3 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (not (= ((_ extract 1 1) abi_word_4) #b0))
                (not (= ((_ extract 2 2) abi_word_4) #b0))
                (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!4 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (not (= ((_ extract 1 1) abi_word_4) #b0))
                (= ((_ extract 2 2) abi_word_4) #b0)
                (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!5 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (not (= ((_ extract 1 1) abi_word_4) #b0))
                (= ((_ extract 2 2) abi_word_4) #b0)
                (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!6 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (= ((_ extract 1 1) abi_word_4) #b0)
                (not (= ((_ extract 2 2) abi_word_4) #b0))
                (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!7 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (= ((_ extract 1 1) abi_word_4) #b0)
                (not (= ((_ extract 2 2) abi_word_4) #b0))
                (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!8 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (= ((_ extract 1 1) abi_word_4) #b0)
                (= ((_ extract 2 2) abi_word_4) #b0)
                (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!9 (and (not (= ((_ extract 0 0) abi_word_4) #b0))
                (= ((_ extract 1 1) abi_word_4) #b0)
                (= ((_ extract 2 2) abi_word_4) #b0)
                (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!10 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (not (= ((_ extract 1 1) abi_word_4) #b0))
                 (not (= ((_ extract 2 2) abi_word_4) #b0))
                 (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!11 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (not (= ((_ extract 1 1) abi_word_4) #b0))
                 (not (= ((_ extract 2 2) abi_word_4) #b0))
                 (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!12 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (not (= ((_ extract 1 1) abi_word_4) #b0))
                 (= ((_ extract 2 2) abi_word_4) #b0)
                 (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!13 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (not (= ((_ extract 1 1) abi_word_4) #b0))
                 (= ((_ extract 2 2) abi_word_4) #b0)
                 (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!14 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (= ((_ extract 1 1) abi_word_4) #b0)
                 (not (= ((_ extract 2 2) abi_word_4) #b0))
                 (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!15 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (= ((_ extract 1 1) abi_word_4) #b0)
                 (not (= ((_ extract 2 2) abi_word_4) #b0))
                 (= ((_ extract 3 3) abi_word_4) #b0)))
      (a!16 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (= ((_ extract 1 1) abi_word_4) #b0)
                 (= ((_ extract 2 2) abi_word_4) #b0)
                 (not (= ((_ extract 3 3) abi_word_4) #b0))))
      (a!17 (and (= ((_ extract 0 0) abi_word_4) #b0)
                 (= ((_ extract 1 1) abi_word_4) #b0)
                 (= ((_ extract 2 2) abi_word_4) #b0)
                 (= ((_ extract 3 3) abi_word_4) #b0))))
(let ((a!18 (ite a!15
                 (bvadd abi_word_0
                        abi_word_1
                        (bvmul #xffffffffffffffff abi_word_2)
                        abi_word_3)
                 (ite a!16
                      (bvadd abi_word_0
                             abi_word_1
                             abi_word_2
                             (bvmul #xffffffffffffffff abi_word_3))
                      (ite a!17
                           (bvadd abi_word_0 abi_word_1 abi_word_2 abi_word_3)
                           #x0000000000000000))))
      (a!26 (ite a!14
                 initial_caller_bytes
                 (ite a!15
                      initial_caller_bytes
                      (ite a!16
                           initial_caller_bytes
                           (ite a!17 initial_caller_bytes initial_caller_bytes))))))
(let ((a!19 (ite a!13
                 (bvadd abi_word_0
                        (bvmul #xffffffffffffffff abi_word_1)
                        abi_word_2
                        abi_word_3)
                 (ite a!14
                      (bvadd abi_word_0
                             abi_word_1
                             (bvmul #xffffffffffffffff abi_word_2)
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!18)))
      (a!27 (ite a!10
                 initial_caller_bytes
                 (ite a!11
                      initial_caller_bytes
                      (ite a!12
                           initial_caller_bytes
                           (ite a!13 initial_caller_bytes a!26))))))
(let ((a!20 (ite a!11
                 (bvadd abi_word_0
                        (bvmul #xffffffffffffffff abi_word_1)
                        (bvmul #xffffffffffffffff abi_word_2)
                        abi_word_3)
                 (ite a!12
                      (bvadd abi_word_0
                             (bvmul #xffffffffffffffff abi_word_1)
                             abi_word_2
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!19)))
      (a!28 (ite a!6
                 initial_caller_bytes
                 (ite a!7
                      initial_caller_bytes
                      (ite a!8
                           initial_caller_bytes
                           (ite a!9 initial_caller_bytes a!27))))))
(let ((a!21 (ite a!9
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        abi_word_1
                        abi_word_2
                        abi_word_3)
                 (ite a!10
                      (bvadd abi_word_0
                             (bvmul #xffffffffffffffff abi_word_1)
                             (bvmul #xffffffffffffffff abi_word_2)
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!20)))
      (a!29 (ite a!2
                 initial_caller_bytes
                 (ite a!3
                      initial_caller_bytes
                      (ite a!4
                           initial_caller_bytes
                           (ite a!5 initial_caller_bytes a!28))))))
(let ((a!22 (ite a!7
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        abi_word_1
                        (bvmul #xffffffffffffffff abi_word_2)
                        abi_word_3)
                 (ite a!8
                      (bvadd (bvmul #xffffffffffffffff abi_word_0)
                             abi_word_1
                             abi_word_2
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!21))))
(let ((a!23 (ite a!5
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        (bvmul #xffffffffffffffff abi_word_1)
                        abi_word_2
                        abi_word_3)
                 (ite a!6
                      (bvadd (bvmul #xffffffffffffffff abi_word_0)
                             abi_word_1
                             (bvmul #xffffffffffffffff abi_word_2)
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!22))))
(let ((a!24 (ite a!3
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        (bvmul #xffffffffffffffff abi_word_1)
                        (bvmul #xffffffffffffffff abi_word_2)
                        abi_word_3)
                 (ite a!4
                      (bvadd (bvmul #xffffffffffffffff abi_word_0)
                             (bvmul #xffffffffffffffff abi_word_1)
                             abi_word_2
                             (bvmul #xffffffffffffffff abi_word_3))
                      a!23))))
(let ((a!25 (distinct (ite true a!1 #x0000000000000000)
                      (ite a!2
                           (bvadd (bvmul #xffffffffffffffff abi_word_0)
                                  (bvmul #xffffffffffffffff abi_word_1)
                                  (bvmul #xffffffffffffffff abi_word_2)
                                  (bvmul #xffffffffffffffff abi_word_3))
                           a!24))))
  (or (distinct (or false) (or false))
      (and (not (or false)) a!25)
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!29))))))))))))

(check-sat)
