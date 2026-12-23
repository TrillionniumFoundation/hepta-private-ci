(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))
                  (concat #x00000000 ((_ extract 31 0) abi_word_3))
                  (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!7 (= ((_ extract 3 0) abi_word_0)
              (bvadd (bvmul #xf ((_ extract 3 0) abi_word_1))
                     (bvmul #xf ((_ extract 3 0) abi_word_2))
                     (bvmul #xf ((_ extract 3 0) abi_word_3))
                     (bvmul #xf ((_ extract 3 0) abi_word_4)))))
      (a!8 (bvadd ((_ extract 31 0) abi_word_0)
                  ((_ extract 31 0) abi_word_1)
                  ((_ extract 31 0) abi_word_2)
                  ((_ extract 31 0) abi_word_3)
                  ((_ extract 31 0) abi_word_4)))
      (a!13 ((_ extract 63 32)
              (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                     (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!16 ((_ extract 63 32)
              (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                     (concat #x00000000 ((_ extract 31 0) abi_word_1))
                     (concat #x00000000 ((_ extract 31 0) abi_word_2)))))
      (a!17 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                          ((_ extract 31 0) abi_word_1)
                          ((_ extract 31 0) abi_word_2))
                   ((_ extract 31 0) abi_word_5)))
      (a!19 ((_ extract 63 32)
              (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                     (concat #x00000000 ((_ extract 31 0) abi_word_1))
                     (concat #x00000000 ((_ extract 31 0) abi_word_2))
                     (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!20 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                          ((_ extract 31 0) abi_word_1)
                          ((_ extract 31 0) abi_word_2)
                          ((_ extract 31 0) abi_word_3))
                   ((_ extract 31 0) abi_word_5)))
      (a!25 (bvadd #x00000000fffffff0
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4))))))
(let ((a!2 (bvule a!1
                  (bvmul #x0000000000000010
                         (concat #x00000000 ((_ extract 31 0) abi_word_0)))))
      (a!3 (bvule a!1
                  (bvmul #x0000000000000010
                         (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!4 (bvule a!1
                  (bvmul #x0000000000000010
                         (concat #x00000000 ((_ extract 31 0) abi_word_2)))))
      (a!5 (bvule a!1
                  (bvmul #x0000000000000010
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!6 (bvule a!1
                  (bvmul #x0000000000000010
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!9 (ite (and (= ((_ extract 63 32) a!1) #x00000000)
                     (bvule a!8 #xfffffff0))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!10 (ite (and (= ((_ extract 63 32) a!1) #x00000000)
                      (bvule a!8 ((_ extract 31 0) abi_word_5)))
                 #xffffffffffffffff
                 #xfffffffffffffffe))
      (a!14 (and (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))))
      (a!24 (or (not (= ((_ extract 63 32) a!1) #x00000000))
                (bvule #xfffffff0 a!8))))
(let ((a!11 (= (bvnot (bvor (ite a!2 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!3 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!4 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!5 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!6 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!7 #xfffffffffffffffe #xffffffffffffffff)
                            a!9
                            a!10))
               #x0000000000000000))
      (a!26 (or (not a!24)
                (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!25))))
(let ((a!12 (and (not a!11)
                 (not (bvule ((_ extract 31 0) abi_word_0)
                             ((_ extract 31 0) abi_word_5)))))
      (a!15 (and (not a!11)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (not a!14)))
      (a!18 (and (not a!11)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (not (and (= a!16 #x00000000) a!17))))
      (a!21 (and (not a!11)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (= a!16 #x00000000)
                 a!17
                 (not (and (= a!19 #x00000000) a!20))))
      (a!22 (and (not a!11)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (= a!16 #x00000000)
                 a!17
                 (= a!19 #x00000000)
                 a!20))
      (a!27 (= (bvnot (bvor (ite a!2 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!3 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!4 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!5 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!6 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!7 #xfffffffffffffffe #xffffffffffffffff)
                            (ite a!26 #xfffffffffffffffe #xffffffffffffffff)
                            a!10))
               #x0000000000000000)))
(let ((a!23 (ite a!18
                 #x0000000000000002
                 (ite a!21
                      #x0000000000000003
                      (ite a!22
                           #x0000000000000004
                           (ite a!11 #x0000000000000005 #x0000000000000000)))))
      (a!28 (and (not a!27)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (= a!16 #x00000000)
                 a!17
                 (= a!19 #x00000000)
                 a!20))
      (a!29 (and (not a!27)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (= a!16 #x00000000)
                 a!17
                 (not (and (= a!19 #x00000000) a!20))))
      (a!30 (and (not a!27)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (= a!13 #x00000000)
                 (bvule (bvadd ((_ extract 31 0) abi_word_0)
                               ((_ extract 31 0) abi_word_1))
                        ((_ extract 31 0) abi_word_5))
                 (not (and (= a!16 #x00000000) a!17))))
      (a!31 (and (not a!27)
                 (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_5))
                 (not a!14)))
      (a!32 (and (not a!27)
                 (not (bvule ((_ extract 31 0) abi_word_0)
                             ((_ extract 31 0) abi_word_5)))))
      (a!35 (ite a!18
                 initial_caller_bytes
                 (ite a!21
                      initial_caller_bytes
                      (ite a!22
                           initial_caller_bytes
                           (ite a!11 initial_caller_bytes initial_caller_bytes))))))
(let ((a!33 (ite a!29
                 #x0000000000000003
                 (ite a!30
                      #x0000000000000002
                      (ite a!31
                           #x0000000000000001
                           (ite a!32 #x0000000000000000 #x0000000000000000)))))
      (a!36 (ite a!29
                 initial_caller_bytes
                 (ite a!30
                      initial_caller_bytes
                      (ite a!31
                           initial_caller_bytes
                           (ite a!32 initial_caller_bytes initial_caller_bytes))))))
(let ((a!34 (and (not (or false))
                 (distinct (ite a!12
                                #x0000000000000000
                                (ite a!15 #x0000000000000001 a!23))
                           (ite a!27
                                #x0000000000000005
                                (ite a!28 #x0000000000000004 a!33))))))
  (or (distinct (or false) (or false))
      a!34
      (distinct (ite a!12
                     initial_caller_bytes
                     (ite a!15 initial_caller_bytes a!35))
                (ite a!27
                     initial_caller_bytes
                     (ite a!28 initial_caller_bytes a!36))))))))))))

(check-sat)
