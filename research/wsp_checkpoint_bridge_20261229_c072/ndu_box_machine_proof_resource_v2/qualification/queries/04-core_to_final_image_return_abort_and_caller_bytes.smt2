(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 9) abi_word_0)
                        #b0000000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 8 0) abi_word_0) #b100000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!2 (ite (and (= ((_ extract 63 9) abi_word_1)
                        #b0000000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 8 0) abi_word_1) #b100000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (ite (and (= ((_ extract 63 9) abi_word_3)
                        #b0000000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 8 0) abi_word_3) #b100000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!4 (ite (and (= ((_ extract 63 9) abi_word_4)
                        #b0000000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 8 0) abi_word_4) #b100000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!6 (or (not (= ((_ extract 63 1) abi_word_0)
                       #b000000000000000000000000000000000000000000000000000000000000000))
               (= ((_ extract 0 0) abi_word_0) #b1)))
      (a!8 (= ((_ extract 127 64)
                (bvmul (concat #x0000000000000000 abi_word_1)
                       (concat #x0000000000000000 abi_word_1)))
              #x0000000000000000))
      (a!10 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0))
                     (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0)))))
      (a!12 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_3)
                        (concat #x0000000000000000 abi_word_3)))
               #x0000000000000000))
      (a!14 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_2)
                        (concat #x0000000000000000 abi_word_2)))
               #x0000000000000000))
      (a!16 (= ((_ extract 127 64)
                 (bvmul (concat #x0000000000000000 abi_word_0)
                        (concat #x0000000000000000 abi_word_0)))
               #x0000000000000000))
      (a!18 (bvmul (concat #x0000000000000000 (bvmul abi_word_1 abi_word_1))
                   (concat #x0000000000000000
                           (bvmul (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!20 (bvmul (concat #x0000000000000000 (bvmul abi_word_3 abi_word_3))
                   (concat #x0000000000000000
                           (bvmul abi_word_1
                                  abi_word_1
                                  (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!22 (bvmul (concat #x0000000000000000 abi_word_4)
                   (concat #x0000000000000000
                           (bvmul abi_word_1
                                  abi_word_1
                                  abi_word_3
                                  abi_word_3
                                  (bvadd #xffffffffffffffff abi_word_0)
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!24 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000 (bvmul abi_word_0 abi_word_0))
                     (concat #x0000000000000000 (bvmul abi_word_2 abi_word_2)))))
      (a!26 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000 abi_word_4)
                     (concat #x0000000000000000
                             (bvmul abi_word_0 abi_word_0 abi_word_2 abi_word_2)))))
      (a!28 ((_ extract 127 64)
              (bvmul (concat #x0000000000000000
                             (bvadd #xffffffffffffffff abi_word_0))
                     (concat #x0000000000000000 (bvmul abi_word_2 abi_word_2)))))
      (a!30 (bvmul (concat #x0000000000000000 (bvmul abi_word_3 abi_word_3))
                   (concat #x0000000000000000
                           (bvmul abi_word_2
                                  abi_word_2
                                  (bvadd #xffffffffffffffff abi_word_0)))))
      (a!32 (bvadd (bvmul abi_word_0
                          abi_word_0
                          abi_word_2
                          abi_word_2
                          abi_word_4)
                   (bvmul abi_word_2
                          abi_word_2
                          abi_word_3
                          abi_word_3
                          (bvadd #xffffffffffffffff abi_word_0))))
      (a!35 (or (not (= ((_ extract 63 9) abi_word_0)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_0))))
      (a!36 (or (not (= ((_ extract 63 9) abi_word_1)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_1))))
      (a!37 (or (not (= ((_ extract 63 16) abi_word_2) #x000000000000))
                (= ((_ extract 15 0) abi_word_2) #xffff)))
      (a!38 (or (not (= ((_ extract 63 9) abi_word_3)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_3))))
      (a!39 (or (not (= ((_ extract 63 9) abi_word_4)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_4))))
      (a!55 (bvmul abi_word_1
                   abi_word_1
                   abi_word_3
                   abi_word_3
                   abi_word_4
                   (bvadd #xffffffffffffffff abi_word_0)
                   (bvadd #xffffffffffffffff abi_word_0))))
(let ((a!5 (bvor (ite (= abi_word_0 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 a!1
                 a!2
                 (ite (= abi_word_2 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 (ite (= ((_ extract 63 16) abi_word_2) #x000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 a!3
                 (ite (= abi_word_4 #x0000000000000000)
                      #xffffffffffffffff
                      #xfffffffffffffffe)
                 a!4))
      (a!40 (bvor (ite (= abi_word_0 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!35) (= abi_word_0 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!36) (= abi_word_1 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_2 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!37) (= abi_word_2 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!38) (= abi_word_3 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_4 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!39) (= abi_word_4 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!62 (not (or (not (bvule a!32 a!55)) (= a!55 a!32)))))
(let ((a!7 (and (not (= (bvnot a!5) #x0000000000000000)) (not a!6)))
      (a!9 (and (not (= (bvnot a!5) #x0000000000000000)) a!6 (not a!8)))
      (a!11 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (not (= a!10 #x0000000000000000))))
      (a!13 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 (not a!12)))
      (a!15 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 (not a!14)))
      (a!17 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 (not a!16)))
      (a!19 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (not (= ((_ extract 127 64) a!18) #x0000000000000000))))
      (a!21 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!20) #x0000000000000000))))
      (a!23 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!22) #x0000000000000000))))
      (a!25 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (not (= a!24 #x0000000000000000))))
      (a!27 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (not (= a!26 #x0000000000000000))))
      (a!29 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (not (= a!28 #x0000000000000000))))
      (a!31 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (not (= ((_ extract 127 64) a!30) #x0000000000000000))))
      (a!33 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (not (bvule (bvmul abi_word_0
                                    abi_word_0
                                    abi_word_2
                                    abi_word_2
                                    abi_word_4)
                             a!32))))
      (a!41 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (not (bvule (bvmul abi_word_0
                                    abi_word_0
                                    abi_word_2
                                    abi_word_2
                                    abi_word_4)
                             a!32))))
      (a!42 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (not (= ((_ extract 127 64) a!30) #x0000000000000000))))
      (a!43 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (not (= a!28 #x0000000000000000))))
      (a!44 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (not (= a!26 #x0000000000000000))))
      (a!45 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (not (= a!24 #x0000000000000000))))
      (a!46 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!22) #x0000000000000000))))
      (a!47 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!20) #x0000000000000000))))
      (a!48 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (not (= ((_ extract 127 64) a!18) #x0000000000000000))))
      (a!49 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 (not a!16)))
      (a!50 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 (not a!14)))
      (a!51 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 (not a!12)))
      (a!52 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (not (= a!10 #x0000000000000000))))
      (a!53 (and (not (= (bvnot a!40) #x0000000000000000)) a!6 (not a!8)))
      (a!54 (and (not (= (bvnot a!40) #x0000000000000000)) (not a!6)))
      (a!56 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!32)
                 (bvule a!55 a!32)))
      (a!57 (and (not (= (bvnot a!5) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!32)
                 (not (bvule a!55 a!32))))
      (a!63 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!32)
                 a!62))
      (a!64 (and (not (= (bvnot a!40) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (= ((_ extract 127 64) a!22) #x0000000000000000)
                 (= a!24 #x0000000000000000)
                 (= a!26 #x0000000000000000)
                 (= a!28 #x0000000000000000)
                 (= ((_ extract 127 64) a!30) #x0000000000000000)
                 (bvule (bvmul abi_word_0
                               abi_word_0
                               abi_word_2
                               abi_word_2
                               abi_word_4)
                        a!32)
                 (or (not (bvule a!32 a!55)) (= a!55 a!32)))))
(let ((a!34 (or a!7
                a!9
                a!11
                a!13
                a!15
                a!17
                a!19
                a!21
                a!23
                a!25
                a!27
                a!29
                a!31
                a!33
                false))
      (a!58 (ite a!7
                 #x0000000000000000
                 (ite (= (bvnot a!5) #x0000000000000000)
                      #x0000000000000002
                      #x0000000000000000)))
      (a!65 (ite a!42
                 #x0000000000000000
                 (ite a!41
                      #x0000000000000000
                      (ite a!63
                           #x0000000000000000
                           (ite a!64 #x0000000000000001 #x0000000000000000)))))
      (a!70 (ite a!7
                 initial_caller_bytes
                 (ite (= (bvnot a!5) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes)))
      (a!74 (ite a!42
                 initial_caller_bytes
                 (ite a!41
                      initial_caller_bytes
                      (ite a!63
                           initial_caller_bytes
                           (ite a!64 initial_caller_bytes initial_caller_bytes))))))
(let ((a!59 (ite a!15
                 #x0000000000000000
                 (ite a!13
                      #x0000000000000000
                      (ite a!11
                           #x0000000000000000
                           (ite a!9 #x0000000000000000 a!58)))))
      (a!66 (ite a!46
                 #x0000000000000000
                 (ite a!45
                      #x0000000000000000
                      (ite a!44
                           #x0000000000000000
                           (ite a!43 #x0000000000000000 a!65)))))
      (a!71 (ite a!15
                 initial_caller_bytes
                 (ite a!13
                      initial_caller_bytes
                      (ite a!11
                           initial_caller_bytes
                           (ite a!9 initial_caller_bytes a!70)))))
      (a!75 (ite a!46
                 initial_caller_bytes
                 (ite a!45
                      initial_caller_bytes
                      (ite a!44
                           initial_caller_bytes
                           (ite a!43 initial_caller_bytes a!74))))))
(let ((a!60 (ite a!23
                 #x0000000000000000
                 (ite a!21
                      #x0000000000000000
                      (ite a!19
                           #x0000000000000000
                           (ite a!17 #x0000000000000000 a!59)))))
      (a!67 (ite a!50
                 #x0000000000000000
                 (ite a!49
                      #x0000000000000000
                      (ite a!48
                           #x0000000000000000
                           (ite a!47 #x0000000000000000 a!66)))))
      (a!72 (ite a!23
                 initial_caller_bytes
                 (ite a!21
                      initial_caller_bytes
                      (ite a!19
                           initial_caller_bytes
                           (ite a!17 initial_caller_bytes a!71)))))
      (a!76 (ite a!50
                 initial_caller_bytes
                 (ite a!49
                      initial_caller_bytes
                      (ite a!48
                           initial_caller_bytes
                           (ite a!47 initial_caller_bytes a!75))))))
(let ((a!61 (ite a!31
                 #x0000000000000000
                 (ite a!29
                      #x0000000000000000
                      (ite a!27
                           #x0000000000000000
                           (ite a!25 #x0000000000000000 a!60)))))
      (a!68 (ite a!54
                 #x0000000000000000
                 (ite a!53
                      #x0000000000000000
                      (ite a!52
                           #x0000000000000000
                           (ite a!51 #x0000000000000000 a!67)))))
      (a!73 (ite a!31
                 initial_caller_bytes
                 (ite a!29
                      initial_caller_bytes
                      (ite a!27
                           initial_caller_bytes
                           (ite a!25 initial_caller_bytes a!72)))))
      (a!77 (ite a!54
                 initial_caller_bytes
                 (ite a!53
                      initial_caller_bytes
                      (ite a!52
                           initial_caller_bytes
                           (ite a!51 initial_caller_bytes a!76))))))
(let ((a!69 (distinct (ite a!56
                           #x0000000000000001
                           (ite a!57
                                #x0000000000000000
                                (ite a!33 #x0000000000000000 a!61)))
                      (ite (= (bvnot a!40) #x0000000000000000)
                           #x0000000000000002
                           a!68)))
      (a!78 (distinct (ite a!56
                           initial_caller_bytes
                           (ite a!57
                                initial_caller_bytes
                                (ite a!33 initial_caller_bytes a!73)))
                      (ite (= (bvnot a!40) #x0000000000000000)
                           initial_caller_bytes
                           a!77))))
  (or (distinct a!34
                (or a!41
                    a!42
                    a!43
                    a!44
                    a!45
                    a!46
                    a!47
                    a!48
                    a!49
                    a!50
                    a!51
                    a!52
                    a!53
                    a!54
                    false))
      (and (not a!34) a!69)
      a!78))))))))))

(check-sat)
