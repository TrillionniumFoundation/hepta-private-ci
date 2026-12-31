(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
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
      (a!34 (bvmul abi_word_1
                   abi_word_1
                   abi_word_3
                   abi_word_3
                   abi_word_4
                   (bvadd #xffffffffffffffff abi_word_0)
                   (bvadd #xffffffffffffffff abi_word_0)))
      (a!38 (or (not (= ((_ extract 63 9) abi_word_0)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_0))))
      (a!39 (or (not (= ((_ extract 63 9) abi_word_1)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_1))))
      (a!40 (or (not (= ((_ extract 63 16) abi_word_2) #x000000000000))
                (= ((_ extract 15 0) abi_word_2) #xffff)))
      (a!41 (or (not (= ((_ extract 63 9) abi_word_3)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_3))))
      (a!42 (or (not (= ((_ extract 63 9) abi_word_4)
                        #b0000000000000000000000000000000000000000000000000000000))
                (bvule #b100000000 ((_ extract 8 0) abi_word_4)))))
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
      (a!43 (bvor (ite (= abi_word_0 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!38) (= abi_word_0 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!39) (= abi_word_1 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_2 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!40) (= abi_word_2 #x000000000000ffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!41) (= abi_word_3 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_4 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  (ite (or (not a!42) (= abi_word_4 #x0000000000000100))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!45 (not (or (not (bvule a!32 a!34)) (= a!34 a!32)))))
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
      (a!35 (and (not (= (bvnot a!5) #x0000000000000000))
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
                 (not (bvule a!34 a!32))))
      (a!36 (and (not (= (bvnot a!5) #x0000000000000000))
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
                 (bvule a!34 a!32)))
      (a!44 (and (not (= (bvnot a!43) #x0000000000000000))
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
                 (or (not (bvule a!32 a!34)) (= a!34 a!32))))
      (a!46 (and (not (= (bvnot a!43) #x0000000000000000))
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
                 a!45))
      (a!47 (and (not (= (bvnot a!43) #x0000000000000000))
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
      (a!48 (and (not (= (bvnot a!43) #x0000000000000000))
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
      (a!49 (and (not (= (bvnot a!43) #x0000000000000000))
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
      (a!50 (and (not (= (bvnot a!43) #x0000000000000000))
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
      (a!51 (and (not (= (bvnot a!43) #x0000000000000000))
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
      (a!52 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (= ((_ extract 127 64) a!20) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!22) #x0000000000000000))))
      (a!53 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (= ((_ extract 127 64) a!18) #x0000000000000000)
                 (not (= ((_ extract 127 64) a!20) #x0000000000000000))))
      (a!54 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 a!16
                 (not (= ((_ extract 127 64) a!18) #x0000000000000000))))
      (a!55 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 a!14
                 (not a!16)))
      (a!56 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 a!12
                 (not a!14)))
      (a!57 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (= a!10 #x0000000000000000)
                 (not a!12)))
      (a!58 (and (not (= (bvnot a!43) #x0000000000000000))
                 a!6
                 a!8
                 (not (= a!10 #x0000000000000000))))
      (a!59 (and (not (= (bvnot a!43) #x0000000000000000)) a!6 (not a!8)))
      (a!60 (and (not (= (bvnot a!43) #x0000000000000000)) (not a!6))))
(let ((a!37 (not (or (= (bvnot a!5) #x0000000000000000)
                     a!7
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
                     a!35
                     a!36
                     false)))
      (a!61 (not (or a!44
                     a!46
                     a!47
                     a!48
                     a!49
                     a!50
                     a!51
                     a!52
                     a!53
                     a!54
                     a!55
                     a!56
                     a!57
                     a!58
                     a!59
                     a!60
                     (= (bvnot a!43) #x0000000000000000)
                     false))))
  (or a!37 a!61))))))

(check-sat)
