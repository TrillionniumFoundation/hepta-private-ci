(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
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
      (a!8 (bvmul #xffffffffffffffff
                  (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                       #x008991c600000000
                       #x0000000000000000)))
      (a!10 (ite (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 #x0089388600000000
                 #x0000000000000000))
      (a!13 (or (not (= ((_ extract 63 34) abi_word_0)
                        #b000000000000000000000000000000))
                (= ((_ extract 33 0) abi_word_0)
                   #b1111111111111111111111111111111111)))
      (a!14 (or (not (= ((_ extract 63 1) abi_word_1)
                        #b000000000000000000000000000000000000000000000000000000000000000))
                (= ((_ extract 0 0) abi_word_1) #b1)))
      (a!15 (or (not (= ((_ extract 15 13) abi_word_0) #b000))
                (bvule #b1000000000000 ((_ extract 12 0) abi_word_0))))
      (a!18 (or (not (= ((_ extract 31 29) abi_word_0) #b000))
                (bvule #b10000000000000000000000000000
                       (concat ((_ extract 28 16) abi_word_0) #x0000))))
      (a!22 (bvadd #xfff66f3791910000
                   (bvmul #x0000008991c60000
                          (concat #x000000000000 ((_ extract 15 0) abi_word_0)))))
      (a!25 (bvadd #xfff6c87791910000
                   (bvmul #x0000000000893886
                          (concat #x00000000
                                  ((_ extract 31 16) abi_word_0)
                                  #x0000))))
      (a!27 (not (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))))
      (a!31 (bvadd #x008000fd91910000
                   (bvmul #x0000000000893886
                          (concat #x00000000
                                  ((_ extract 31 16) abi_word_0)
                                  #x0000))))
      (a!34 (bvadd #x008000fd91910000
                   (bvmul #x0000008991c60000
                          (concat #x000000000000 ((_ extract 15 0) abi_word_0))))))
(let ((a!3 (bvor a!2
                 (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                      #x0000000000000001
                      #x0000000000000000)))
      (a!9 (bvadd #x008000fd91910000
                  (bvmul #x0000008991c60000
                         (concat #x000000000000 ((_ extract 15 0) abi_word_0)))
                  a!8))
      (a!11 (bvadd #x008000fd91910000
                   (bvmul #x0000000000893886
                          (concat #x00000000
                                  ((_ extract 31 16) abi_word_0)
                                  #x0000))
                   (bvmul #xffffffffffffffff a!10)))
      (a!16 (ite (or (not a!15) (= ((_ extract 15 0) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000))
      (a!19 (ite (or (not a!18) (= ((_ extract 31 16) abi_word_0) #x1000))
                 #x0000000000000001
                 #x0000000000000000)))
(let ((a!7 (bvor (ite (= ((_ extract 63 34) abi_word_0)
                         #b000000000000000000000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (= ((_ extract 63 1) abi_word_1)
                         #b000000000000000000000000000000000000000000000000000000000000000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (bvnot a!1)
                 (bvnot a!3)
                 (bvnot a!4)
                 (bvnot (bvor (ite a!5 #x0000000000000001 #x0000000000000000)
                              a!6))))
      (a!17 (bvor a!16
                  (ite (bvule #xf000 ((_ extract 15 0) abi_word_0))
                       #x0000000000000001
                       #x0000000000000000))))
(let ((a!12 (ite true
                 (ite (= (bvnot a!7) #x0000000000000000)
                      #xffffffffffffffff
                      (ite (= abi_word_1 #x0000000000000000) a!9 a!11))
                 #x0000000000000000))
      (a!20 (bvor (ite (or (not a!13) (= abi_word_0 #x00000003ffffffff))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!14) (= abi_word_1 #x0000000000000001))
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot a!1)
                  (bvnot a!17)
                  (bvnot a!4)
                  (bvnot (bvor a!19 a!6)))))
(let ((a!21 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!23 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!20) #x0000000000000000)))
      (a!24 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!26 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!20) #x0000000000000000)))
      (a!28 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!27
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!29 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!27
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!20) #x0000000000000000)))
      (a!30 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!27
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!32 (and (bvule #xf000 ((_ extract 15 0) abi_word_0))
                 a!27
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!20) #x0000000000000000)))
      (a!33 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!35 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!20) #x0000000000000000)))
      (a!36 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!37 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 (bvule #xf0000000
                        (concat ((_ extract 31 16) abi_word_0) #x0000))
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!20) #x0000000000000000)))
      (a!38 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!27
                 (= abi_word_1 #x0000000000000000)
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!39 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!27
                 (= abi_word_1 #x0000000000000000)
                 (= (bvnot a!20) #x0000000000000000)))
      (a!40 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!27
                 (not (= abi_word_1 #x0000000000000000))
                 (not (= (bvnot a!20) #x0000000000000000))))
      (a!41 (and (not (bvule #xf000 ((_ extract 15 0) abi_word_0)))
                 a!27
                 (not (= abi_word_1 #x0000000000000000))
                 (= (bvnot a!20) #x0000000000000000))))
(let ((a!42 (ite a!38
                 a!34
                 (ite a!39
                      #xffffffffffffffff
                      (ite a!40
                           a!31
                           (ite a!41 #xffffffffffffffff #x0000000000000000)))))
      (a!46 (ite a!38
                 initial_caller_bytes
                 (ite a!39
                      initial_caller_bytes
                      (ite a!40
                           initial_caller_bytes
                           (ite a!41 initial_caller_bytes initial_caller_bytes))))))
(let ((a!43 (ite a!33
                 a!34
                 (ite a!35
                      #xffffffffffffffff
                      (ite a!36 a!25 (ite a!37 #xffffffffffffffff a!42)))))
      (a!47 (ite a!33
                 initial_caller_bytes
                 (ite a!35
                      initial_caller_bytes
                      (ite a!36
                           initial_caller_bytes
                           (ite a!37 initial_caller_bytes a!46))))))
(let ((a!44 (ite a!28
                 a!22
                 (ite a!29
                      #xffffffffffffffff
                      (ite a!30 a!31 (ite a!32 #xffffffffffffffff a!43)))))
      (a!48 (ite a!28
                 initial_caller_bytes
                 (ite a!29
                      initial_caller_bytes
                      (ite a!30
                           initial_caller_bytes
                           (ite a!32 initial_caller_bytes a!47))))))
(let ((a!45 (ite a!21
                 a!22
                 (ite a!23
                      #xffffffffffffffff
                      (ite a!24 a!25 (ite a!26 #xffffffffffffffff a!44)))))
      (a!49 (ite a!21
                 initial_caller_bytes
                 (ite a!23
                      initial_caller_bytes
                      (ite a!24
                           initial_caller_bytes
                           (ite a!26 initial_caller_bytes a!48))))))
  (or (distinct (or false) (or false))
      (and (not (or false)) (distinct a!12 a!45))
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!49))))))))))))

(check-sat)
