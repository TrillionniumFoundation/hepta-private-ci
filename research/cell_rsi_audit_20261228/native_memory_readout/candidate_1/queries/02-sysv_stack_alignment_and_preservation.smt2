(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffd8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (not (bvule #xf0000000
                       (concat ((_ extract 31 16) abi_word_0) #x0000))))
      (a!3 (or (not (= ((_ extract 63 34) abi_word_0)
                       #b000000000000000000000000000000))
               (= ((_ extract 33 0) abi_word_0)
                  #b1111111111111111111111111111111111)))
      (a!4 (or (not (= ((_ extract 63 1) abi_word_1)
                       #b000000000000000000000000000000000000000000000000000000000000000))
               (= ((_ extract 0 0) abi_word_1) #b1)))
      (a!5 (bvor (ite (= ((_ extract 32 32) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 15 0) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!6 (or (not (= ((_ extract 15 13) abi_word_0) #b000))
               (bvule #b1000000000000 ((_ extract 12 0) abi_word_0))))
      (a!9 (bvor (ite (= ((_ extract 33 33) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 31 16) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!10 (or (not (= ((_ extract 31 29) abi_word_0) #b000))
                (bvule #b10000000000000000000000000000
                       (concat ((_ extract 28 16) abi_word_0) #x0000))))
      (a!12 (ite (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 #x0000000000000001
                 #x0000000000000000))
      (a!14 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                         (bvadd initial_rsp #x0000000000000008))
                      (= native_register_3 native_register_3)
                      (= native_register_5 native_register_5)
                      (= native_register_12 native_register_12)
                      (= native_register_13 native_register_13)
                      (= native_register_14 native_register_14)
                      (= native_register_15 native_register_15)))))
(let ((a!7 (ite (or (not a!6) (= ((_ extract 15 0) abi_word_0) #x1000))
                #x0000000000000001
                #x0000000000000000))
      (a!11 (ite (or (not a!10) (= ((_ extract 31 16) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000)))
(let ((a!8 (bvor a!7
                 (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                      #x0000000000000001
                      #x0000000000000000))))
(let ((a!13 (bvor (ite (or (not a!3) (= abi_word_0 #x00000003ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!4) (= abi_word_1 #x0000000000000001))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!5)
                  (bvnot a!8)
                  (bvnot a!9)
                  (bvnot (bvor a!11 a!12)))))
(let ((a!15 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!2
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!16 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!2
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!17 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!2
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!18 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!2
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!19 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!20 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!21 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!22 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!23 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!2
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!24 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!2
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!25 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!26 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14))
      (a!27 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!13) #x0000000000000000)
                 a!14))
      (a!28 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!13) #x0000000000000000))
                 a!14)))
  (or a!1
      a!15
      a!16
      a!17
      a!18
      a!19
      a!20
      a!21
      a!22
      (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
           a!2
           (not (= abi_word_1 #x0000000000000000))
           (= (bvnot a!13) #x0000000000000000)
           a!14)
      a!23
      (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
           a!2
           (= abi_word_1 #x0000000000000000)
           (= (bvnot a!13) #x0000000000000000)
           a!14)
      a!24
      a!25
      a!26
      a!27
      a!28
      false)))))))

(check-sat)
