(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvor (ite (= ((_ extract 32 32) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 15 0) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!2 (ite (and (= ((_ extract 15 13) abi_word_0) #b000)
                     (bvule ((_ extract 12 0) abi_word_0) #b1000000000000))
                #x0000000000000001
                #x0000000000000000))
      (a!4 (bvor (ite (= ((_ extract 33 33) abi_word_0) #b0)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 31 16) abi_word_0) #x0000)
                      #x0000000000000001
                      #x0000000000000000)))
      (a!5 (and (= ((_ extract 31 29) abi_word_0) #b000)
                (bvule (concat ((_ extract 28 16) abi_word_0) #x0000)
                       #b10000000000000000000000000000)))
      (a!6 (ite (bvule #xf0000000
                       (concat ((_ extract 31 16) abi_word_0) #x0000))
                #x0000000000000001
                #x0000000000000000))
      (a!7 (ite (and (= ((_ extract 63 2) abi_word_1)
                        #b00000000000000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 1 0) abi_word_1) #b10))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!8 (ite (and (= ((_ extract 63 13) abi_word_3)
                        #b000000000000000000000000000000000000000000000000000)
                     (bvule ((_ extract 12 0) abi_word_3) #b1000000000000))
                #x0000000000000001
                #x0000000000000000))
      (a!11 (bvnot (bvor (ite (= abi_word_2 #x0000000000000000)
                              #xfffffffffffffffe
                              #xffffffffffffffff)
                         (ite (= abi_word_3 #x0000000000000000)
                              #xfffffffffffffffe
                              #xffffffffffffffff))))
      (a!13 ((_ extract 63 32)
              (bvmul #x0000000000010000
                     (concat #x000000000000 ((_ extract 15 0) abi_word_3)))))
      (a!14 ((_ extract 31 16)
              (bvmul #x00010000 (concat #x0000 ((_ extract 15 0) abi_word_3)))))
      (a!17 (or (not (= ((_ extract 63 34) abi_word_0)
                        #b000000000000000000000000000000))
                (= ((_ extract 33 0) abi_word_0)
                   #b1111111111111111111111111111111111)))
      (a!18 (or (not (= ((_ extract 15 13) abi_word_0) #b000))
                (bvule #b1000000000000 ((_ extract 12 0) abi_word_0))))
      (a!21 (or (not (= ((_ extract 31 29) abi_word_0) #b000))
                (bvule #b10000000000000000000000000000
                       (concat ((_ extract 28 16) abi_word_0) #x0000))))
      (a!23 (or (not (= ((_ extract 63 2) abi_word_1)
                        #b00000000000000000000000000000000000000000000000000000000000000))
                (bvule #b10 ((_ extract 1 0) abi_word_1))))
      (a!24 (or (not (= ((_ extract 63 1) abi_word_2)
                        #b000000000000000000000000000000000000000000000000000000000000000))
                (= ((_ extract 0 0) abi_word_2) #b1)))
      (a!25 (or (not (= ((_ extract 63 13) abi_word_3)
                        #b000000000000000000000000000000000000000000000000000))
                (bvule #b1000000000000 ((_ extract 12 0) abi_word_3)))))
(let ((a!3 (bvor a!2
                 (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                      #x0000000000000001
                      #x0000000000000000)))
      (a!9 (bvnot (bvor a!8
                        (ite (bvule #xfffffffffffff000 abi_word_3)
                             #x0000000000000001
                             #x0000000000000000))))
      (a!15 (ite (= abi_word_2 #x0000000000000000)
                 (concat ((_ extract 63 33) abi_word_0)
                         #b1
                         ((_ extract 31 16) abi_word_0)
                         ((_ extract 15 0) abi_word_3))
                 (concat (bvor ((_ extract 63 32) abi_word_0) a!13 #x00000002)
                         a!14
                         ((_ extract 15 0) abi_word_0))))
      (a!19 (ite (or (not a!18) (= ((_ extract 15 0) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000))
      (a!22 (ite (or (not a!21) (= ((_ extract 31 16) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000))
      (a!26 (bvor (ite (or (not a!25) (= abi_word_3 #x0000000000001000))
                       #x0000000000000001
                       #x0000000000000000)
                  (ite (bvule #xfffffffffffff000 abi_word_3)
                       #x0000000000000001
                       #x0000000000000000))))
(let ((a!10 (bvor (ite (= ((_ extract 63 1) abi_word_2)
                          #b000000000000000000000000000000000000000000000000000000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!9))
      (a!20 (bvor a!19
                  (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                       #x0000000000000001
                       #x0000000000000000))))
(let ((a!12 (bvor (ite (= ((_ extract 63 34) abi_word_0)
                          #b000000000000000000000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!1)
                  (bvnot a!3)
                  (bvnot a!4)
                  (bvnot (bvor (ite a!5 #x0000000000000001 #x0000000000000000)
                               a!6))
                  a!7
                  (bvnot (ite (= abi_word_1 #x0000000000000001)
                              (bvnot a!10)
                              a!11))))
      (a!27 (bvor (ite (or (not a!17) (= abi_word_0 #x00000003ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!1)
                  (bvnot a!20)
                  (bvnot a!4)
                  (bvnot (bvor a!22 a!6))
                  (ite (or (not a!23) (= abi_word_1 #x0000000000000002))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!24) (= abi_word_2 #x0000000000000001))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!26)))
      (a!36 (bvor (ite (or (not a!17) (= abi_word_0 #x00000003ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!1)
                  (bvnot a!20)
                  (bvnot a!4)
                  (bvnot (bvor a!22 a!6))
                  (ite (or (not a!23) (= abi_word_1 #x0000000000000002))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_2 #x0000000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_3 #x0000000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!16 (ite (= (bvnot a!12) #x0000000000000000)
                 #xffffffffffffffff
                 (ite (= abi_word_1 #x0000000000000001)
                      a!15
                      (ite (= abi_word_1 #x0000000000000000)
                           abi_word_0
                           #x0000000000000000))))
      (a!28 (and (= abi_word_1 #x0000000000000001)
                 (= abi_word_2 #x0000000000000000)
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!27) #x0000000000000000))))
      (a!29 (and (= abi_word_1 #x0000000000000001)
                 (= abi_word_2 #x0000000000000000)
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!27) #x0000000000000000)))
      (a!30 (and (= abi_word_1 #x0000000000000001)
                 (= abi_word_2 #x0000000000000000)
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!27) #x0000000000000000))))
      (a!31 (and (= abi_word_1 #x0000000000000001)
                 (= abi_word_2 #x0000000000000000)
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!27) #x0000000000000000)))
      (a!32 (and (= abi_word_1 #x0000000000000001)
                 (not (= abi_word_2 #x0000000000000000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!27) #x0000000000000000))))
      (a!33 (and (= abi_word_1 #x0000000000000001)
                 (not (= abi_word_2 #x0000000000000000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!27) #x0000000000000000)))
      (a!34 (and (= abi_word_1 #x0000000000000001)
                 (not (= abi_word_2 #x0000000000000000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!27) #x0000000000000000))))
      (a!35 (and (= abi_word_1 #x0000000000000001)
                 (not (= abi_word_2 #x0000000000000000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!27) #x0000000000000000)))
      (a!37 (and (not (= abi_word_1 #x0000000000000001))
                 (= abi_word_2 #x0000000000000000)
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!36) #x0000000000000000))))
      (a!38 (and (not (= abi_word_1 #x0000000000000001))
                 (= abi_word_2 #x0000000000000000)
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!36) #x0000000000000000)))
      (a!39 (and (not (= abi_word_1 #x0000000000000001))
                 (= abi_word_2 #x0000000000000000)
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!36) #x0000000000000000))))
      (a!40 (and (not (= abi_word_1 #x0000000000000001))
                 (= abi_word_2 #x0000000000000000)
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!36) #x0000000000000000)))
      (a!41 (and (not (= abi_word_1 #x0000000000000001))
                 (not (= abi_word_2 #x0000000000000000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!36) #x0000000000000000))))
      (a!42 (and (not (= abi_word_1 #x0000000000000001))
                 (not (= abi_word_2 #x0000000000000000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!36) #x0000000000000000)))
      (a!43 (and (not (= abi_word_1 #x0000000000000001))
                 (not (= abi_word_2 #x0000000000000000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!36) #x0000000000000000))))
      (a!44 (and (not (= abi_word_1 #x0000000000000001))
                 (not (= abi_word_2 #x0000000000000000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!36) #x0000000000000000))))
(let ((a!45 (ite a!41
                 abi_word_0
                 (ite a!42
                      #xffffffffffffffff
                      (ite a!43
                           #x0000000000000000
                           (ite a!44 #xffffffffffffffff #x0000000000000000)))))
      (a!51 (ite a!41
                 initial_caller_bytes
                 (ite a!42
                      initial_caller_bytes
                      (ite a!43
                           initial_caller_bytes
                           (ite a!44 initial_caller_bytes initial_caller_bytes))))))
(let ((a!46 (ite a!37
                 abi_word_0
                 (ite a!38
                      #xffffffffffffffff
                      (ite a!39
                           #x0000000000000000
                           (ite a!40 #xffffffffffffffff a!45)))))
      (a!52 (ite a!37
                 initial_caller_bytes
                 (ite a!38
                      initial_caller_bytes
                      (ite a!39
                           initial_caller_bytes
                           (ite a!40 initial_caller_bytes a!51))))))
(let ((a!47 (ite a!34
                 (concat (bvor ((_ extract 63 32) abi_word_0) a!13 #x00000002)
                         a!14
                         ((_ extract 15 0) abi_word_0))
                 (ite a!35 #xffffffffffffffff a!46)))
      (a!53 (ite a!32
                 initial_caller_bytes
                 (ite a!33
                      initial_caller_bytes
                      (ite a!34
                           initial_caller_bytes
                           (ite a!35 initial_caller_bytes a!52))))))
(let ((a!48 (ite a!32
                 (concat (bvor ((_ extract 63 32) abi_word_0) a!13 #x00000002)
                         a!14
                         ((_ extract 15 0) abi_word_0))
                 (ite a!33 #xffffffffffffffff a!47)))
      (a!54 (ite a!28
                 initial_caller_bytes
                 (ite a!29
                      initial_caller_bytes
                      (ite a!30
                           initial_caller_bytes
                           (ite a!31 initial_caller_bytes a!53))))))
(let ((a!49 (ite a!29
                 #xffffffffffffffff
                 (ite a!30
                      (concat ((_ extract 63 33) abi_word_0)
                              #b1
                              ((_ extract 31 16) abi_word_0)
                              ((_ extract 15 0) abi_word_3))
                      (ite a!31 #xffffffffffffffff a!48)))))
(let ((a!50 (distinct (ite true a!16 #x0000000000000000)
                      (ite a!28
                           (concat ((_ extract 63 33) abi_word_0)
                                   #b1
                                   ((_ extract 31 16) abi_word_0)
                                   ((_ extract 15 0) abi_word_3))
                           a!49))))
  (or (distinct (or false) (or false))
      (and (not (or false)) a!50)
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!54))))))))))))))

(check-sat)
