(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 16) abi_word_4) #x000000000000)
                     (bvule ((_ extract 15 0) abi_word_4) #x8000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!2 (ite (and (= ((_ extract 63 16) abi_word_2) #x000000000000)
                     (bvule ((_ extract 15 0) abi_word_2) #x8000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (bvule (bvmul abi_word_1 abi_word_2)
                  (bvadd (bvmul abi_word_1 abi_word_2)
                         (bvmul abi_word_0 abi_word_5))))
      (a!7 (or (not (= ((_ extract 63 16) abi_word_0) #x000000000000))
               (= ((_ extract 15 0) abi_word_0) #xffff)))
      (a!8 (or (not (= ((_ extract 63 16) abi_word_1) #x000000000000))
               (= ((_ extract 15 0) abi_word_1) #xffff)))
      (a!9 (or (not (= ((_ extract 63 32) abi_word_3) #x00000000))
               (= ((_ extract 31 0) abi_word_3) #xffffffff)))
      (a!10 (or (not (= ((_ extract 63 16) abi_word_4) #x000000000000))
                (bvule #x8000 ((_ extract 15 0) abi_word_4))))
      (a!11 (or (not (= ((_ extract 63 16) abi_word_2) #x000000000000))
                (bvule #x8000 ((_ extract 15 0) abi_word_2))))
      (a!12 (or (not (= ((_ extract 63 32) abi_word_5) #x00000000))
                (= ((_ extract 31 0) abi_word_5) #xffffffff)))
      (a!16 (bvule (bvadd (bvmul abi_word_1 abi_word_2)
                          (bvmul abi_word_0 abi_word_5))
                   (bvmul abi_word_0 (bvadd abi_word_3 abi_word_4)))))
(let ((a!3 (bvor (ite (= abi_word_0 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 16) abi_word_0) #x000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_1 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 16) abi_word_1) #x000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_3 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 32) abi_word_3) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 a!1
                 a!2
                 (ite (= abi_word_5 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 32) abi_word_5) #x00000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!13 (bvor (ite (= abi_word_0 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!7) (= abi_word_0 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!8) (= abi_word_1 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_3 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!9) (= abi_word_3 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!10) (= abi_word_4 #x0000000000008000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!11) (= abi_word_2 #x0000000000008000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_5 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!12) (= abi_word_5 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!4 (and (not (= (bvnot a!3) #x0000000000000000))
                (not (bvule abi_word_3 (bvadd abi_word_3 abi_word_4)))))
      (a!6 (and (not (= (bvnot a!3) #x0000000000000000))
                (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                (not a!5)))
      (a!14 (and (not (= (bvnot a!13) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 (not a!5)))
      (a!15 (and (not (= (bvnot a!13) #x0000000000000000))
                 (not (bvule abi_word_3 (bvadd abi_word_3 abi_word_4)))))
      (a!17 (and (not (= (bvnot a!3) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 a!16))
      (a!18 (and (not (= (bvnot a!3) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 (not a!16)))
      (a!20 (and (not (= (bvnot a!13) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 (not a!16)))
      (a!21 (and (not (= (bvnot a!13) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 a!16)))
(let ((a!19 (ite a!4
                 #x0000000000000000
                 (ite (= (bvnot a!3) #x0000000000000000)
                      #x0000000000000002
                      #x0000000000000000)))
      (a!22 (ite a!15
                 #x0000000000000000
                 (ite a!14
                      #x0000000000000000
                      (ite a!20
                           #x0000000000000000
                           (ite a!21 #x0000000000000001 #x0000000000000000)))))
      (a!24 (ite a!4
                 initial_caller_bytes
                 (ite (= (bvnot a!3) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes)))
      (a!25 (ite a!15
                 initial_caller_bytes
                 (ite a!14
                      initial_caller_bytes
                      (ite a!20
                           initial_caller_bytes
                           (ite a!21 initial_caller_bytes initial_caller_bytes))))))
(let ((a!23 (distinct (ite a!17
                           #x0000000000000001
                           (ite a!18
                                #x0000000000000000
                                (ite a!6 #x0000000000000000 a!19)))
                      (ite (= (bvnot a!13) #x0000000000000000)
                           #x0000000000000002
                           a!22)))
      (a!26 (distinct (ite a!17
                           initial_caller_bytes
                           (ite a!18
                                initial_caller_bytes
                                (ite a!6 initial_caller_bytes a!24)))
                      (ite (= (bvnot a!13) #x0000000000000000)
                           initial_caller_bytes
                           a!25))))
  (or (distinct (or a!4 a!6 false) (or a!14 a!15 false))
      (and (not (or a!4 a!6 false)) a!23)
      a!26)))))))

(check-sat)
