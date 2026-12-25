(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (or (not (= ((_ extract 31 4) abi_word_0) #x0000000))
               (bvule #x8 ((_ extract 3 0) abi_word_0))))
      (a!3 (or (not (= ((_ extract 31 4) abi_word_1) #x0000000))
               (bvule #x8 ((_ extract 3 0) abi_word_1))))
      (a!5 (or (not (= ((_ extract 31 4) abi_word_3) #x0000000))
               (bvule #x8 ((_ extract 3 0) abi_word_3))))
      (a!6 ((_ extract 63 32)
             (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                    (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!9 (bvadd #x0000000000000008
                  (bvmul #x0000000000000008
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!10 (bvule (bvadd #x00000008
                          (bvmul #x00000008 ((_ extract 31 0) abi_word_4)))
                   ((_ extract 31 0) abi_word_3)))
      (a!14 (and (bvule #x80000000 ((_ extract 31 0) abi_word_0))
                 (not (= ((_ extract 31 0) abi_word_0) #x80000000))))
      (a!16 (and (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_1))
                 (not (= ((_ extract 31 0) abi_word_1)
                         ((_ extract 31 0) abi_word_0)))))
      (a!18 (and (bvule ((_ extract 31 0) abi_word_0)
                        ((_ extract 31 0) abi_word_2))
                 (not (= ((_ extract 31 0) abi_word_2)
                         ((_ extract 31 0) abi_word_0)))))
      (a!20 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_0))))
      (a!23 (bvule ((_ extract 31 0) abi_word_3)
                   (bvadd #x00000008
                          (bvmul #x00000008 ((_ extract 31 0) abi_word_4)))))
      (a!25 (bvadd #x0000000000000008
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3))))))
(let ((a!2 (bvor (ite a!1 #x0000000000000000 #x0000000000000001)
                 (ite (bvule ((_ extract 31 0) abi_word_0) #x80000000)
                      #x0000000000000000
                      #x0000000000000001)))
      (a!4 (bvor (ite a!3 #x0000000000000000 #x0000000000000001)
                 (ite (bvule ((_ extract 31 0) abi_word_1)
                             ((_ extract 31 0) abi_word_0))
                      #x0000000000000000
                      #x0000000000000001)))
      (a!7 (and (= a!6 #x00000000)
                (bvule (bvadd ((_ extract 31 0) abi_word_2)
                              ((_ extract 31 0) abi_word_3))
                       ((_ extract 31 0) abi_word_0))))
      (a!11 (ite (and (= ((_ extract 63 32) a!9) #x00000000) a!10)
                 #x0000000000000000
                 #x0000000000000001))
      (a!15 (= (bvor (ite a!1 #x0000000000000000 #x0000000000000001)
                     (ite a!14 #x0000000000000001 #x0000000000000000))
               #x0000000000000000))
      (a!17 (= (bvor (ite a!3 #x0000000000000000 #x0000000000000001)
                     (ite a!16 #x0000000000000001 #x0000000000000000))
               #x0000000000000000))
      (a!19 (or (not (= a!6 #x00000000))
                (bvule ((_ extract 31 0) abi_word_0)
                       (bvadd ((_ extract 31 0) abi_word_2)
                              ((_ extract 31 0) abi_word_3)))))
      (a!21 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_2)) a!20)))
      (a!24 (or (not (= ((_ extract 63 32) a!9) #x00000000)) a!23))
      (a!26 (= (bvmul #xfffffffffffffff8
                      (concat #x00000000 ((_ extract 31 0) abi_word_4)))
               a!25)))
(let ((a!8 (bvor (ite (bvule ((_ extract 31 0) abi_word_1)
                             ((_ extract 31 0) abi_word_2))
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (bvule ((_ extract 31 0) abi_word_2)
                             ((_ extract 31 0) abi_word_0))
                      #x0000000000000000
                      #x0000000000000001)
                 (ite a!5 #x0000000000000000 #x0000000000000001)
                 (ite (= ((_ extract 2 0) abi_word_3) #b000)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite a!7 #x0000000000000000 #x0000000000000001)))
      (a!12 (bvor (ite (= ((_ extract 31 0) abi_word_5) #x00000000)
                       #x0000000000000000
                       #x0000000000000001)
                  a!11))
      (a!22 (bvor (ite (bvule ((_ extract 31 0) abi_word_1)
                              ((_ extract 31 0) abi_word_2))
                       #x0000000000000000
                       #x0000000000000001)
                  (ite a!18 #x0000000000000001 #x0000000000000000)
                  (ite a!5 #x0000000000000000 #x0000000000000001)
                  (ite (= ((_ extract 2 0) abi_word_3) #b000)
                       #x0000000000000000
                       #x0000000000000001)
                  (ite (and a!19 a!21) #x0000000000000001 #x0000000000000000)))
      (a!27 (bvor (ite (= ((_ extract 31 0) abi_word_5) #x00000000)
                       #x0000000000000000
                       #x0000000000000001)
                  (ite (and a!24 (not a!26))
                       #x0000000000000001
                       #x0000000000000000))))
(let ((a!13 (ite true
                 (bvor (ite (= a!2 #x0000000000000000)
                            #x0000000000000000
                            #x0000000000000001)
                       (ite (= a!4 #x0000000000000000)
                            #x0000000000000000
                            #x0000000000000002)
                       (ite (= a!8 #x0000000000000000)
                            #x0000000000000000
                            #x0000000000000004)
                       (ite (= a!12 #x0000000000000000)
                            #x0000000000000000
                            #x0000000000000008))
                 #x0000000000000000))
      (a!28 (and (not a!15)
                 (not a!17)
                 (not (= a!22 #x0000000000000000))
                 (not (= a!27 #x0000000000000000))))
      (a!29 (and (not a!15)
                 (not a!17)
                 (not (= a!22 #x0000000000000000))
                 (= a!27 #x0000000000000000)))
      (a!30 (and (not a!15)
                 (not a!17)
                 (= a!22 #x0000000000000000)
                 (not (= a!27 #x0000000000000000))))
      (a!31 (and (not a!15)
                 (not a!17)
                 (= a!22 #x0000000000000000)
                 (= a!27 #x0000000000000000)))
      (a!32 (and (not a!15)
                 a!17
                 (not (= a!22 #x0000000000000000))
                 (not (= a!27 #x0000000000000000))))
      (a!33 (and (not a!15)
                 a!17
                 (not (= a!22 #x0000000000000000))
                 (= a!27 #x0000000000000000)))
      (a!34 (and (not a!15)
                 a!17
                 (= a!22 #x0000000000000000)
                 (not (= a!27 #x0000000000000000))))
      (a!35 (and (not a!15)
                 a!17
                 (= a!22 #x0000000000000000)
                 (= a!27 #x0000000000000000)))
      (a!36 (and a!15
                 (not a!17)
                 (not (= a!22 #x0000000000000000))
                 (not (= a!27 #x0000000000000000))))
      (a!37 (and a!15
                 (not a!17)
                 (not (= a!22 #x0000000000000000))
                 (= a!27 #x0000000000000000)))
      (a!38 (and a!15
                 (not a!17)
                 (= a!22 #x0000000000000000)
                 (not (= a!27 #x0000000000000000))))
      (a!39 (and a!15
                 (not a!17)
                 (= a!22 #x0000000000000000)
                 (= a!27 #x0000000000000000)))
      (a!40 (and a!15
                 a!17
                 (not (= a!22 #x0000000000000000))
                 (not (= a!27 #x0000000000000000))))
      (a!41 (and a!15
                 a!17
                 (not (= a!22 #x0000000000000000))
                 (= a!27 #x0000000000000000)))
      (a!42 (and a!15
                 a!17
                 (= a!22 #x0000000000000000)
                 (not (= a!27 #x0000000000000000)))))
(let ((a!43 (ite a!42
                 #x0000000000000008
                 (ite (and a!15
                           a!17
                           (= a!22 #x0000000000000000)
                           (= a!27 #x0000000000000000))
                      #x0000000000000000
                      #x0000000000000000)))
      (a!48 (ite a!42
                 initial_caller_bytes
                 (ite (and a!15
                           a!17
                           (= a!22 #x0000000000000000)
                           (= a!27 #x0000000000000000))
                      initial_caller_bytes
                      initial_caller_bytes))))
(let ((a!44 (ite a!38
                 #x000000000000000a
                 (ite a!39
                      #x0000000000000002
                      (ite a!40
                           #x000000000000000c
                           (ite a!41 #x0000000000000004 a!43)))))
      (a!49 (ite a!38
                 initial_caller_bytes
                 (ite a!39
                      initial_caller_bytes
                      (ite a!40
                           initial_caller_bytes
                           (ite a!41 initial_caller_bytes a!48))))))
(let ((a!45 (ite a!34
                 #x0000000000000009
                 (ite a!35
                      #x0000000000000001
                      (ite a!36
                           #x000000000000000e
                           (ite a!37 #x0000000000000006 a!44)))))
      (a!50 (ite a!34
                 initial_caller_bytes
                 (ite a!35
                      initial_caller_bytes
                      (ite a!36
                           initial_caller_bytes
                           (ite a!37 initial_caller_bytes a!49))))))
(let ((a!46 (ite a!30
                 #x000000000000000b
                 (ite a!31
                      #x0000000000000003
                      (ite a!32
                           #x000000000000000d
                           (ite a!33 #x0000000000000005 a!45)))))
      (a!51 (ite a!30
                 initial_caller_bytes
                 (ite a!31
                      initial_caller_bytes
                      (ite a!32
                           initial_caller_bytes
                           (ite a!33 initial_caller_bytes a!50))))))
(let ((a!47 (and (not (or false))
                 (distinct a!13
                           (ite a!28
                                #x000000000000000f
                                (ite a!29 #x0000000000000007 a!46))))))
  (or (distinct (or false) (or false))
      a!47
      (distinct (ite true initial_caller_bytes initial_caller_bytes)
                (ite a!28
                     initial_caller_bytes
                     (ite a!29 initial_caller_bytes a!51))))))))))))))

(check-sat)
