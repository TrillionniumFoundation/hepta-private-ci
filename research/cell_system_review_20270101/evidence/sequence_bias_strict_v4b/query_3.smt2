(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (or (not (= ((_ extract 63 28) abi_word_0) #x000000000))
               (bvule #x8000000 ((_ extract 27 0) abi_word_0))))
      (a!2 (or (not (= ((_ extract 63 29) abi_word_2)
                       #b00000000000000000000000000000000000))
               (bvule #b10000000000000000000000000000
                      ((_ extract 28 0) abi_word_2))))
      (a!3 (not (= ((_ extract 63 28) (bvadd abi_word_0 abi_word_2))
                   #x000000000)))
      (a!9 (= ((_ extract 63 28)
                (bvadd (bvmul #xffffffffffffffff abi_word_0)
                       (bvmul #xffffffffffffffff abi_word_2)))
              #x000000000))
      (a!10 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!14 (not (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))))
      (a!15 (= ((_ extract 63 28)
                 (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
               #x000000000))
      (a!16 (bvule #x8000000
                   (bvadd ((_ extract 27 0) abi_word_0)
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!20 (= ((_ extract 63 28)
                 (bvadd (bvmul #xffffffffffffffff abi_word_0) abi_word_2))
               #x000000000))
      (a!21 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          ((_ extract 27 0) abi_word_2))))
      (a!26 (not (= ((_ extract 63 28) (bvmul #xffffffffffffffff abi_word_0))
                    #x000000000))))
(let ((a!4 (or a!3
               (bvule #x8000000
                      (bvadd ((_ extract 27 0) abi_word_0)
                             ((_ extract 27 0) abi_word_2)))))
      (a!11 (or (not (or (not a!9) a!10))
                (= abi_word_0
                   (bvadd #xfffffffff8000000
                          (bvmul #xffffffffffffffff abi_word_2)))))
      (a!17 (or (not (or (not a!15) a!16))
                (= abi_word_0 (bvadd #x0000000008000000 abi_word_2))))
      (a!22 (or (not (or (not a!20) a!21))
                (= abi_word_2 (bvadd #x0000000008000000 abi_word_0))))
      (a!27 (or a!26
                (bvule #x8000000
                       (bvmul #xfffffff ((_ extract 27 0) abi_word_0))))))
(let ((a!5 (or (not a!4)
               (= abi_word_0
                  (bvadd #x0000000008000000
                         (bvmul #xffffffffffffffff abi_word_2)))))
      (a!12 (bvor (ite (or (not a!1) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!11 #xfffffffffffffffe #xffffffffffffffff)))
      (a!18 (bvor (ite (or (not a!1) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!17 #xfffffffffffffffe #xffffffffffffffff)))
      (a!23 (bvor (ite (or (not a!1) (= abi_word_0 #x0000000008000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!22 #xfffffffffffffffe #xffffffffffffffff)))
      (a!31 (bvor (ite (or (not a!27) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!11 #xfffffffffffffffe #xffffffffffffffff)))
      (a!33 (bvor (ite (or (not a!27) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!17 #xfffffffffffffffe #xffffffffffffffff)))
      (a!35 (bvor (ite (or (not a!27) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #xffffffffffffff00 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!22 #xfffffffffffffffe #xffffffffffffffff))))
(let ((a!6 (bvor (ite (or (not a!1) (= abi_word_0 #x0000000008000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 7 0) abi_word_1) #x00)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= abi_word_1 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite a!5 #xfffffffffffffffe #xffffffffffffffff)))
      (a!13 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!12) #x0000000000000000))))
      (a!19 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 a!14
                 (not (= (bvnot a!18) #x0000000000000000))))
      (a!24 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!23) #x0000000000000000)))
      (a!25 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!23) #x0000000000000000))))
      (a!28 (bvor (ite (or (not a!27) (= abi_word_0 #xfffffffff8000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 (bvmul #x0000000000000100 abi_word_2))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!2) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!5 #xfffffffffffffffe #xffffffffffffffff)))
      (a!32 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!31) #x0000000000000000))))
      (a!34 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 a!14
                 (not (= (bvnot a!33) #x0000000000000000))))
      (a!36 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!35) #x0000000000000000)))
      (a!37 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!35) #x0000000000000000)))))
(let ((a!7 (and (not (bvule #x8000000000000000 abi_word_0))
                (not (bvule #x8000000000000000 abi_word_1))
                (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                (= (bvnot a!6) #x0000000000000000)))
      (a!8 (and (not (bvule #x8000000000000000 abi_word_0))
                (not (bvule #x8000000000000000 abi_word_1))
                (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                (not (= (bvnot a!6) #x0000000000000000))))
      (a!29 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (= (bvnot a!28) #x0000000000000000)))
      (a!30 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (not (= (bvnot a!28) #x0000000000000000)))))
(let ((a!38 (or a!7
                a!8
                (and (not (bvule #x8000000000000000 abi_word_0))
                     (not (bvule #x8000000000000000 abi_word_1))
                     (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                     (= (bvnot a!12) #x0000000000000000))
                a!13
                (and (not (bvule #x8000000000000000 abi_word_0))
                     (bvule #x8000000000000000 abi_word_1)
                     a!14
                     (= (bvnot a!18) #x0000000000000000))
                a!19
                a!24
                a!25
                a!29
                a!30
                (and (bvule #x8000000000000000 abi_word_0)
                     (not (bvule #x8000000000000000 abi_word_1))
                     (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                     (= (bvnot a!31) #x0000000000000000))
                a!32
                (and (bvule #x8000000000000000 abi_word_0)
                     (bvule #x8000000000000000 abi_word_1)
                     a!14
                     (= (bvnot a!33) #x0000000000000000))
                a!34
                a!36
                a!37
                false)))
  (or (not (or true false)) (not a!38)))))))))

(check-sat)
