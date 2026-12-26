(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvor (ite (= ((_ extract 63 32) abi_word_0) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_1) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_2) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_3) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_4) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 32) abi_word_5) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!5 (or (not (= ((_ extract 63 32) abi_word_0) #x00000000))
               (= ((_ extract 31 0) abi_word_0) #xffffffff)))
      (a!6 (or (not (= ((_ extract 63 32) abi_word_1) #x00000000))
               (= ((_ extract 31 0) abi_word_1) #xffffffff)))
      (a!7 (or (not (= ((_ extract 63 32) abi_word_2) #x00000000))
               (= ((_ extract 31 0) abi_word_2) #xffffffff)))
      (a!8 (or (not (= ((_ extract 63 32) abi_word_3) #x00000000))
               (= ((_ extract 31 0) abi_word_3) #xffffffff)))
      (a!9 (or (not (= ((_ extract 63 32) abi_word_4) #x00000000))
               (= ((_ extract 31 0) abi_word_4) #xffffffff)))
      (a!10 (or (not (= ((_ extract 63 32) abi_word_5) #x00000000))
                (= ((_ extract 31 0) abi_word_5) #xffffffff)))
      (a!12 (= abi_word_1
               (bvadd (bvmul #xffffffffffffffff abi_word_2)
                      (bvmul #xffffffffffffffff abi_word_3)
                      abi_word_0)))
      (a!22 (or (not (bvule abi_word_3 (bvadd abi_word_4 abi_word_5)))
                (= abi_word_4
                   (bvadd (bvmul #xffffffffffffffff abi_word_5) abi_word_3)))))
(let ((a!2 (and (not (= (bvnot a!1) #x0000000000000000))
                (not (bvule abi_word_1 (bvadd abi_word_1 abi_word_2)))))
      (a!3 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (not (bvule (bvadd abi_word_1 abi_word_2)
                            (bvadd abi_word_1 abi_word_2 abi_word_3)))))
      (a!4 (and (not (= (bvnot a!1) #x0000000000000000))
                (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                (bvule (bvadd abi_word_1 abi_word_2)
                       (bvadd abi_word_1 abi_word_2 abi_word_3))
                (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                (not (bvule abi_word_4 (bvadd abi_word_4 abi_word_5)))))
      (a!11 (bvor (ite (or (not a!5) (= abi_word_0 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!6) (= abi_word_1 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!7) (= abi_word_2 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!8) (= abi_word_3 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!9) (= abi_word_4 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!10) (= abi_word_5 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!16 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 (bvule abi_word_4 (bvadd abi_word_4 abi_word_5))
                 (bvule (bvadd abi_word_4 abi_word_5) abi_word_3)))
      (a!17 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)
                 (bvule abi_word_4 (bvadd abi_word_4 abi_word_5))
                 (not (bvule (bvadd abi_word_4 abi_word_5) abi_word_3))))
      (a!18 (and (not (= (bvnot a!1) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (not (= (bvadd abi_word_1 abi_word_2 abi_word_3) abi_word_0)))))
(let ((a!13 (and (not (= (bvnot a!11) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!12
                 (not (bvule abi_word_4 (bvadd abi_word_4 abi_word_5)))))
      (a!14 (and (not (= (bvnot a!11) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (not (bvule (bvadd abi_word_1 abi_word_2)
                             (bvadd abi_word_1 abi_word_2 abi_word_3)))))
      (a!15 (and (not (= (bvnot a!11) #x0000000000000000))
                 (not (bvule abi_word_1 (bvadd abi_word_1 abi_word_2)))))
      (a!19 (ite a!2
                 #x0000000000000000
                 (ite (= (bvnot a!1) #x0000000000000000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!21 (and (not (= (bvnot a!11) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 (not a!12)))
      (a!23 (and (not (= (bvnot a!11) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!12
                 (bvule abi_word_4 (bvadd abi_word_4 abi_word_5))
                 (not a!22)))
      (a!24 (and (not (= (bvnot a!11) #x0000000000000000))
                 (bvule abi_word_1 (bvadd abi_word_1 abi_word_2))
                 (bvule (bvadd abi_word_1 abi_word_2)
                        (bvadd abi_word_1 abi_word_2 abi_word_3))
                 a!12
                 (bvule abi_word_4 (bvadd abi_word_4 abi_word_5))
                 a!22))
      (a!27 (ite a!2
                 initial_caller_bytes
                 (ite (= (bvnot a!1) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes))))
(let ((a!20 (ite a!17
                 #x0000000000000003
                 (ite a!4
                      #x0000000000000000
                      (ite a!18
                           #x0000000000000002
                           (ite a!3 #x0000000000000000 a!19)))))
      (a!25 (ite a!21
                 #x0000000000000002
                 (ite a!13
                      #x0000000000000000
                      (ite a!23
                           #x0000000000000003
                           (ite a!24 #x0000000000000000 #x0000000000000000)))))
      (a!28 (ite a!17
                 initial_caller_bytes
                 (ite a!4
                      initial_caller_bytes
                      (ite a!18
                           initial_caller_bytes
                           (ite a!3 initial_caller_bytes a!27)))))
      (a!29 (ite a!21
                 initial_caller_bytes
                 (ite a!13
                      initial_caller_bytes
                      (ite a!23
                           initial_caller_bytes
                           (ite a!24 initial_caller_bytes initial_caller_bytes))))))
(let ((a!26 (distinct (ite a!16 #x0000000000000000 a!20)
                      (ite (= (bvnot a!11) #x0000000000000000)
                           #x0000000000000001
                           (ite a!15
                                #x0000000000000000
                                (ite a!14 #x0000000000000000 a!25)))))
      (a!30 (distinct (ite a!16 initial_caller_bytes a!28)
                      (ite (= (bvnot a!11) #x0000000000000000)
                           initial_caller_bytes
                           (ite a!15
                                initial_caller_bytes
                                (ite a!14 initial_caller_bytes a!29))))))
  (or (distinct (or a!2 a!3 a!4 false) (or a!13 a!14 a!15 false))
      (and (not (or a!2 a!3 a!4 false)) a!26)
      a!30)))))))

(check-sat)
