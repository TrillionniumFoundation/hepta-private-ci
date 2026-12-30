(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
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
      (a!7 (bvule (bvadd (bvmul abi_word_1 abi_word_2)
                         (bvmul abi_word_0 abi_word_5))
                  (bvmul abi_word_0 (bvadd abi_word_3 abi_word_4))))
      (a!11 (or (not (= ((_ extract 63 16) abi_word_0) #x000000000000))
                (= ((_ extract 15 0) abi_word_0) #xffff)))
      (a!12 (or (not (= ((_ extract 63 16) abi_word_1) #x000000000000))
                (= ((_ extract 15 0) abi_word_1) #xffff)))
      (a!13 (or (not (= ((_ extract 63 32) abi_word_3) #x00000000))
                (= ((_ extract 31 0) abi_word_3) #xffffffff)))
      (a!14 (or (not (= ((_ extract 63 16) abi_word_4) #x000000000000))
                (bvule #x8000 ((_ extract 15 0) abi_word_4))))
      (a!15 (or (not (= ((_ extract 63 16) abi_word_2) #x000000000000))
                (bvule #x8000 ((_ extract 15 0) abi_word_2))))
      (a!16 (or (not (= ((_ extract 63 32) abi_word_5) #x00000000))
                (= ((_ extract 31 0) abi_word_5) #xffffffff))))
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
      (a!17 (bvor (ite (= abi_word_0 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!11) (= abi_word_0 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!12) (= abi_word_1 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_3 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!13) (= abi_word_3 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_4 #x0000000000008000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!15) (= abi_word_2 #x0000000000008000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_5 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!16) (= abi_word_5 #x00000000ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!4 (and (not (= (bvnot a!3) #x0000000000000000))
                (not (bvule abi_word_3 (bvadd abi_word_3 abi_word_4)))))
      (a!6 (and (not (= (bvnot a!3) #x0000000000000000))
                (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                (not a!5)))
      (a!8 (and (not (= (bvnot a!3) #x0000000000000000))
                (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                a!5
                (not a!7)))
      (a!9 (and (not (= (bvnot a!3) #x0000000000000000))
                (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                a!5
                a!7))
      (a!18 (and (not (= (bvnot a!17) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 a!7))
      (a!19 (and (not (= (bvnot a!17) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 a!5
                 (not a!7)))
      (a!20 (and (not (= (bvnot a!17) #x0000000000000000))
                 (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))
                 (not a!5)))
      (a!21 (and (not (= (bvnot a!17) #x0000000000000000))
                 (not (bvule abi_word_3 (bvadd abi_word_3 abi_word_4))))))
(let ((a!10 (not (or (= (bvnot a!3) #x0000000000000000) a!4 a!6 a!8 a!9 false)))
      (a!22 (not (or a!18
                     a!19
                     a!20
                     a!21
                     (= (bvnot a!17) #x0000000000000000)
                     false))))
  (or a!10 a!22))))))

(check-sat)
