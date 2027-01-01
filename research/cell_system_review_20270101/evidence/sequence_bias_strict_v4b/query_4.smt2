(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (= (ite (bvule #x8000000000000000 abi_word_0)
                   ((_ extract 63 28) (bvmul #xffffffffffffffff abi_word_0))
                   ((_ extract 63 28) abi_word_0))
              #x000000000))
      (a!2 (bvule (ite (bvule #x8000000000000000 abi_word_0)
                       (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                       ((_ extract 27 0) abi_word_0))
                  #x8000000))
      (a!3 (ite (= (bvmul #x0000000000000100 abi_word_2)
                   (ite (bvule #x8000000000000000 abi_word_1)
                        (bvmul #xffffffffffffffff abi_word_1)
                        abi_word_1))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!4 (ite (and (= ((_ extract 63 29) abi_word_2)
                        #b00000000000000000000000000000000000)
                     (bvule ((_ extract 28 0) abi_word_2)
                            #b10000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (bvadd abi_word_0
                  (ite (bvule #x8000000000000000 abi_word_1)
                       (bvmul #xffffffffffffffff abi_word_2)
                       abi_word_2)))
      (a!6 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                  (bvmul #xffffffffffffffff
                         (ite (bvule #x8000000000000000 abi_word_1)
                              (bvmul #xffffffffffffffff abi_word_2)
                              abi_word_2))))
      (a!7 (ite (bvule #x8000000000000000 abi_word_1)
                (bvmul #xfffffff ((_ extract 27 0) abi_word_2))
                ((_ extract 27 0) abi_word_2)))
      (a!12 (not (= ((_ extract 63 28) (bvmul #xffffffffffffffff abi_word_0))
                    #x000000000)))
      (a!14 (or (not (= ((_ extract 63 29) abi_word_2)
                        #b00000000000000000000000000000000000))
                (bvule #b10000000000000000000000000000
                       ((_ extract 28 0) abi_word_2))))
      (a!15 (= ((_ extract 63 28)
                 (bvadd (bvmul #xffffffffffffffff abi_word_0) abi_word_2))
               #x000000000))
      (a!16 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          ((_ extract 27 0) abi_word_2))))
      (a!21 (not (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))))
      (a!22 (= ((_ extract 63 28)
                 (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
               #x000000000))
      (a!23 (bvule #x8000000
                   (bvadd ((_ extract 27 0) abi_word_0)
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!28 (= ((_ extract 63 28)
                 (bvadd (bvmul #xffffffffffffffff abi_word_0)
                        (bvmul #xffffffffffffffff abi_word_2)))
               #x000000000))
      (a!29 (bvule #x8000000
                   (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                          (bvmul #xfffffff ((_ extract 27 0) abi_word_2)))))
      (a!34 (not (= ((_ extract 63 28) (bvadd abi_word_0 abi_word_2))
                    #x000000000)))
      (a!40 (or (not (= ((_ extract 63 28) abi_word_0) #x000000000))
                (bvule #x8000000 ((_ extract 27 0) abi_word_0)))))
(let ((a!8 (ite (bvule #x8000000000000000 a!5)
                (bvadd (bvmul #xfffffff ((_ extract 27 0) abi_word_0))
                       (bvmul #xfffffff a!7))
                (bvadd ((_ extract 27 0) abi_word_0) a!7)))
      (a!13 (or a!12
                (bvule #x8000000
                       (bvmul #xfffffff ((_ extract 27 0) abi_word_0)))))
      (a!17 (or (not (or (not a!15) a!16))
                (= abi_word_2 (bvadd #x0000000008000000 abi_word_0))))
      (a!24 (or (not (or (not a!22) a!23))
                (= abi_word_0 (bvadd #x0000000008000000 abi_word_2))))
      (a!30 (or (not (or (not a!28) a!29))
                (= abi_word_0
                   (bvadd #xfffffffff8000000
                          (bvmul #xffffffffffffffff abi_word_2)))))
      (a!35 (or a!34
                (bvule #x8000000
                       (bvadd ((_ extract 27 0) abi_word_0)
                              ((_ extract 27 0) abi_word_2))))))
(let ((a!9 (and (= (ite (bvule #x8000000000000000 a!5)
                        ((_ extract 63 28) a!6)
                        ((_ extract 63 28) a!5))
                   #x000000000)
                (bvule a!8 #x8000000)))
      (a!18 (bvor (ite (or (not a!13) (= abi_word_0 #xfffffffff8000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!17 #xfffffffffffffffe #xffffffffffffffff)))
      (a!25 (bvor (ite (or (not a!13) (= abi_word_0 #xfffffffff8000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!24 #xfffffffffffffffe #xffffffffffffffff)))
      (a!31 (bvor (ite (or (not a!13) (= abi_word_0 #xfffffffff8000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!30 #xfffffffffffffffe #xffffffffffffffff)))
      (a!36 (or (not a!35)
                (= abi_word_0
                   (bvadd #x0000000008000000
                          (bvmul #xffffffffffffffff abi_word_2)))))
      (a!41 (bvor (ite (or (not a!40) (= abi_word_0 #x0000000008000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!17 #xfffffffffffffffe #xffffffffffffffff)))
      (a!44 (bvor (ite (or (not a!40) (= abi_word_0 #x0000000008000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!24 #xfffffffffffffffe #xffffffffffffffff)))
      (a!47 (bvor (ite (or (not a!40) (= abi_word_0 #x0000000008000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!30 #xfffffffffffffffe #xffffffffffffffff))))
(let ((a!10 (bvor (ite (and a!1 a!2) #xfffffffffffffffe #xffffffffffffffff)
                  (ite (= ((_ extract 7 0) abi_word_1) #x00)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  a!3
                  (ite (= abi_word_1 #x0000000000000000)
                       #xffffffffffffffff
                       #xfffffffffffffffe)
                  a!4
                  (ite a!9 #xfffffffffffffffe #xffffffffffffffff)))
      (a!19 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!18) #x0000000000000000))))
      (a!20 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!18) #x0000000000000000)))
      (a!26 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 a!21
                 (not (= (bvnot a!25) #x0000000000000000))))
      (a!27 (and (bvule #x8000000000000000 abi_word_0)
                 (bvule #x8000000000000000 abi_word_1)
                 a!21
                 (= (bvnot a!25) #x0000000000000000)))
      (a!32 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!31) #x0000000000000000))))
      (a!33 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (= (bvnot a!31) #x0000000000000000)))
      (a!37 (bvor (ite (or (not a!13) (= abi_word_0 #xfffffffff8000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!36 #xfffffffffffffffe #xffffffffffffffff)))
      (a!42 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (not (= (bvnot a!41) #x0000000000000000))))
      (a!43 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 (bvule #x8000000000000000
                        (bvadd abi_word_0 (bvmul #xffffffffffffffff abi_word_2)))
                 (= (bvnot a!41) #x0000000000000000)))
      (a!45 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 a!21
                 (not (= (bvnot a!44) #x0000000000000000))))
      (a!46 (and (not (bvule #x8000000000000000 abi_word_0))
                 (bvule #x8000000000000000 abi_word_1)
                 a!21
                 (= (bvnot a!44) #x0000000000000000)))
      (a!48 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (not (= (bvnot a!47) #x0000000000000000))))
      (a!49 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2))
                 (= (bvnot a!47) #x0000000000000000)))
      (a!50 (bvor (ite (or (not a!40) (= abi_word_0 #x0000000008000000))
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
                  (ite (or (not a!14) (= abi_word_2 #x0000000010000000))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite a!36 #xfffffffffffffffe #xffffffffffffffff))))
(let ((a!11 (ite (= (bvnot a!10) #x0000000000000000)
                 #xffffffffffffffff
                 (bvadd #x0000000008000000
                        abi_word_0
                        (ite (bvule #x8000000000000000 abi_word_1)
                             (bvmul #xffffffffffffffff abi_word_2)
                             abi_word_2))))
      (a!38 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (not (= (bvnot a!37) #x0000000000000000))))
      (a!39 (and (bvule #x8000000000000000 abi_word_0)
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (= (bvnot a!37) #x0000000000000000)))
      (a!51 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (not (= (bvnot a!50) #x0000000000000000))))
      (a!52 (and (not (bvule #x8000000000000000 abi_word_0))
                 (not (bvule #x8000000000000000 abi_word_1))
                 (not (bvule #x8000000000000000 (bvadd abi_word_0 abi_word_2)))
                 (= (bvnot a!50) #x0000000000000000))))
(let ((a!53 (ite a!48
                 (bvadd #x0000000008000000 abi_word_0 abi_word_2)
                 (ite a!49
                      #xffffffffffffffff
                      (ite a!51
                           (bvadd #x0000000008000000 abi_word_0 abi_word_2)
                           (ite a!52 #xffffffffffffffff #x0000000000000000)))))
      (a!59 (ite a!48
                 initial_caller_bytes
                 (ite a!49
                      initial_caller_bytes
                      (ite a!51
                           initial_caller_bytes
                           (ite a!52 initial_caller_bytes initial_caller_bytes))))))
(let ((a!54 (ite a!43
                 #xffffffffffffffff
                 (ite a!45
                      (bvadd #x0000000008000000
                             abi_word_0
                             (bvmul #xffffffffffffffff abi_word_2))
                      (ite a!46 #xffffffffffffffff a!53))))
      (a!60 (ite a!42
                 initial_caller_bytes
                 (ite a!43
                      initial_caller_bytes
                      (ite a!45
                           initial_caller_bytes
                           (ite a!46 initial_caller_bytes a!59))))))
(let ((a!55 (ite a!39
                 #xffffffffffffffff
                 (ite a!42
                      (bvadd #x0000000008000000
                             abi_word_0
                             (bvmul #xffffffffffffffff abi_word_2))
                      a!54)))
      (a!61 (ite a!32
                 initial_caller_bytes
                 (ite a!33
                      initial_caller_bytes
                      (ite a!38
                           initial_caller_bytes
                           (ite a!39 initial_caller_bytes a!60))))))
(let ((a!56 (ite a!32
                 (bvadd #x0000000008000000 abi_word_0 abi_word_2)
                 (ite a!33
                      #xffffffffffffffff
                      (ite a!38
                           (bvadd #x0000000008000000 abi_word_0 abi_word_2)
                           a!55))))
      (a!62 (ite a!19
                 initial_caller_bytes
                 (ite a!20
                      initial_caller_bytes
                      (ite a!26
                           initial_caller_bytes
                           (ite a!27 initial_caller_bytes a!61))))))
(let ((a!57 (ite a!20
                 #xffffffffffffffff
                 (ite a!26
                      (bvadd #x0000000008000000
                             abi_word_0
                             (bvmul #xffffffffffffffff abi_word_2))
                      (ite a!27 #xffffffffffffffff a!56)))))
(let ((a!58 (distinct (ite true a!11 #x0000000000000000)
                      (ite a!19
                           (bvadd #x0000000008000000
                                  abi_word_0
                                  (bvmul #xffffffffffffffff abi_word_2))
                           a!57))))
  (or (distinct (or false) (or false))
      (and (not (or false)) a!58)
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!62))))))))))))))

(check-sat)
