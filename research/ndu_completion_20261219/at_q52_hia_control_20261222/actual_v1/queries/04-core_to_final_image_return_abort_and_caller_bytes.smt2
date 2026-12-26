(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 4) abi_word_0) #x000000000000000)
                     (bvule ((_ extract 3 0) abi_word_0) #x9))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (or (not (= ((_ extract 63 4) abi_word_0) #x000000000000000))
               (bvule #x9 ((_ extract 3 0) abi_word_0))))
      (a!4 (or (not (= ((_ extract 63 52) abi_word_1) #x000))
               (= ((_ extract 51 0) abi_word_1) #xfffffffffffff)))
      (a!9 (not (and (= ((_ extract 63 52) abi_word_1) #x000)
                     (bvule ((_ extract 51 0) abi_word_1) #xffcd7485e392c))))
      (a!11 (not (and (= ((_ extract 63 3) abi_word_0)
                         #b0000000000000000000000000000000000000000000000000000000000000)
                      (bvule ((_ extract 2 0) abi_word_0) #b100))))
      (a!14 (or (not (= ((_ extract 63 3) abi_word_0)
                        #b0000000000000000000000000000000000000000000000000000000000000))
                (bvule #b100 ((_ extract 2 0) abi_word_0))))
      (a!16 (or (not (= ((_ extract 63 52) abi_word_1) #x000))
                (bvule #xffcd7485e392c ((_ extract 51 0) abi_word_1)))))
(let ((a!2 (bvor a!1
                 (ite (= ((_ extract 63 52) abi_word_1) #x000)
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!5 (bvor (ite (or (not a!3) (= abi_word_0 #x0000000000000009))
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!4) (= abi_word_1 #x000fffffffffffff))
                      #xfffffffffffffffe
                      #xffffffffffffffff))))
(let ((a!6 (distinct (or (= (bvnot a!2) #x0000000000000000) false)
                     (or (= (bvnot a!5) #x0000000000000000) false)))
      (a!7 (not (or (= (bvnot a!2) #x0000000000000000) false)))
      (a!8 (and (not (= (bvnot a!2) #x0000000000000000))
                (= ((_ extract 63 3) abi_word_0)
                   #b0000000000000000000000000000000000000000000000000000000000000)
                (bvule ((_ extract 2 0) abi_word_0) #b100)
                (= ((_ extract 63 52) abi_word_1) #x000)
                (bvule ((_ extract 51 0) abi_word_1) #xffcd7485e392c)))
      (a!10 (and (not (= (bvnot a!2) #x0000000000000000))
                 (= ((_ extract 63 3) abi_word_0)
                    #b0000000000000000000000000000000000000000000000000000000000000)
                 (bvule ((_ extract 2 0) abi_word_0) #b100)
                 a!9))
      (a!12 (and (not (= (bvnot a!2) #x0000000000000000)) a!11))
      (a!15 (and (not (= (bvnot a!5) #x0000000000000000))
                 (not (or (not a!14) (= abi_word_0 #x0000000000000004)))))
      (a!17 (and (not (= (bvnot a!5) #x0000000000000000))
                 (or (not a!14) (= abi_word_0 #x0000000000000004))
                 (not (or (not a!16) (= abi_word_1 #x000ffcd7485e392c)))))
      (a!18 (and (not (= (bvnot a!5) #x0000000000000000))
                 (or (not a!14) (= abi_word_0 #x0000000000000004))
                 (or (not a!16) (= abi_word_1 #x000ffcd7485e392c)))))
(let ((a!13 (ite a!12
                 #x0000000000000000
                 (ite (= (bvnot a!2) #x0000000000000000)
                      #x0000000000000000
                      #x0000000000000000)))
      (a!19 (ite (= (bvnot a!5) #x0000000000000000)
                 #x0000000000000000
                 (ite a!15
                      #x0000000000000000
                      (ite a!17
                           #x0000000000000002
                           (ite a!18 #x0000000000000000 #x0000000000000000)))))
      (a!21 (ite a!12
                 initial_caller_bytes
                 (ite (= (bvnot a!2) #x0000000000000000)
                      initial_caller_bytes
                      initial_caller_bytes)))
      (a!22 (ite (= (bvnot a!5) #x0000000000000000)
                 initial_caller_bytes
                 (ite a!15
                      initial_caller_bytes
                      (ite a!17
                           initial_caller_bytes
                           (ite a!18 initial_caller_bytes initial_caller_bytes))))))
(let ((a!20 (and a!7
                 (distinct (ite a!8
                                #x0000000000000000
                                (ite a!10 #x0000000000000002 a!13))
                           a!19))))
  (or a!6
      a!20
      (distinct (ite a!8
                     initial_caller_bytes
                     (ite a!10 initial_caller_bytes a!21))
                a!22))))))))

(check-sat)
