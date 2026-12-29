(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (not (bvule #xf0000000
                       (concat ((_ extract 31 16) abi_word_0) #x0000))))
      (a!2 (or (not (= ((_ extract 63 34) abi_word_0)
                       #b000000000000000000000000000000))
               (= ((_ extract 33 0) abi_word_0)
                  #b1111111111111111111111111111111111)))
      (a!3 (or (not (= ((_ extract 63 1) abi_word_1)
                       #b000000000000000000000000000000000000000000000000000000000000000))
               (= ((_ extract 0 0) abi_word_1) #b1)))
      (a!4 (bvor (ite (= ((_ extract 32 32) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 15 0) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!5 (or (not (= ((_ extract 15 13) abi_word_0) #b000))
               (bvule #b1000000000000 ((_ extract 12 0) abi_word_0))))
      (a!8 (bvor (ite (= ((_ extract 33 33) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 31 16) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!9 (or (not (= ((_ extract 31 29) abi_word_0) #b000))
               (bvule #b10000000000000000000000000000
                      (concat ((_ extract 28 16) abi_word_0) #x0000))))
      (a!11 (ite (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 #x0000000000000001
                 #x0000000000000000)))
(let ((a!6 (ite (or (not a!5) (= ((_ extract 15 0) abi_word_0) #x1000))
                #x0000000000000001
                #x0000000000000000))
      (a!10 (ite (or (not a!9) (= ((_ extract 31 16) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000)))
(let ((a!7 (bvor a!6
                 (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                      #x0000000000000001
                      #x0000000000000000))))
(let ((a!12 (bvor (ite (or (not a!2) (= abi_word_0 #x00000003ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!3) (= abi_word_1 #x0000000000000001))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!4)
                  (bvnot a!7)
                  (bvnot a!8)
                  (bvnot (bvor a!10 a!11)))))
(let ((a!13 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!1
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!12) #x0000000000000000)))
      (a!14 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!1
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!15 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!1
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!12) #x0000000000000000)))
      (a!16 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!1
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!17 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!12) #x0000000000000000)))
      (a!18 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!19 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!12) #x0000000000000000)))
      (a!20 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!21 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!1
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!22 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!1
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!23 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!12) #x0000000000000000)))
      (a!24 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!25 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!12) #x0000000000000000)))
      (a!26 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!12) #x0000000000000000)))))
(let ((a!27 (or a!13
                a!14
                a!15
                a!16
                a!17
                a!18
                a!19
                a!20
                (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                     a!1
                     (not (= abi_word_1 #x0000000000000000))
                     (= (bvnot a!12) #x0000000000000000))
                a!21
                (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                     a!1
                     (= abi_word_1 #x0000000000000000)
                     (= (bvnot a!12) #x0000000000000000))
                a!22
                a!23
                a!24
                a!25
                a!26
                false)))
  (or (not (or true false)) (not a!27)))))))))

(check-sat)
