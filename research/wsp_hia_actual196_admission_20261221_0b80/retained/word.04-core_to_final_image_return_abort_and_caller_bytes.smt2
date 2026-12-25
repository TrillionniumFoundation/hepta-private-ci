(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvor (ite (= ((_ extract 31 0) abi_word_0)
                         ((_ extract 31 0) abi_word_2))
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 31 0) abi_word_1)
                         ((_ extract 31 0) abi_word_3))
                      #x0000000000000000
                      #x0000000000000001))))
(let ((a!2 (bvor (ite (= a!1 #x0000000000000000)
                      #x0000000000000000
                      #x0000000000000001)
                 (ite (= ((_ extract 30 20) abi_word_1) #b11111111111)
                      #x0000000000000002
                      #x0000000000000000)
                 (ite (= ((_ extract 30 20) abi_word_5) #b11111111111)
                      #x0000000000000004
                      #x0000000000000000)))
      (a!3 (and (not (= a!1 #x0000000000000000))
                (= ((_ extract 30 20) abi_word_1) #b11111111111)
                (= ((_ extract 30 20) abi_word_5) #b11111111111)))
      (a!4 (and (not (= a!1 #x0000000000000000))
                (= ((_ extract 30 20) abi_word_1) #b11111111111)
                (not (= ((_ extract 30 20) abi_word_5) #b11111111111))))
      (a!5 (and (not (= a!1 #x0000000000000000))
                (not (= ((_ extract 30 20) abi_word_1) #b11111111111))
                (= ((_ extract 30 20) abi_word_5) #b11111111111)))
      (a!6 (and (not (= a!1 #x0000000000000000))
                (not (= ((_ extract 30 20) abi_word_1) #b11111111111))
                (not (= ((_ extract 30 20) abi_word_5) #b11111111111))))
      (a!7 (and (= a!1 #x0000000000000000)
                (= ((_ extract 30 20) abi_word_1) #b11111111111)
                (= ((_ extract 30 20) abi_word_5) #b11111111111)))
      (a!8 (and (= a!1 #x0000000000000000)
                (= ((_ extract 30 20) abi_word_1) #b11111111111)
                (not (= ((_ extract 30 20) abi_word_5) #b11111111111))))
      (a!9 (and (= a!1 #x0000000000000000)
                (not (= ((_ extract 30 20) abi_word_1) #b11111111111))
                (= ((_ extract 30 20) abi_word_5) #b11111111111)))
      (a!10 (and (= a!1 #x0000000000000000)
                 (not (= ((_ extract 30 20) abi_word_1) #b11111111111))
                 (not (= ((_ extract 30 20) abi_word_5) #b11111111111)))))
(let ((a!11 (ite a!7
                 #x0000000000000006
                 (ite a!8
                      #x0000000000000002
                      (ite a!9
                           #x0000000000000004
                           (ite a!10 #x0000000000000000 #x0000000000000000)))))
      (a!13 (ite a!7
                 initial_caller_bytes
                 (ite a!8
                      initial_caller_bytes
                      (ite a!9
                           initial_caller_bytes
                           (ite a!10 initial_caller_bytes initial_caller_bytes))))))
(let ((a!12 (ite a!3
                 #x0000000000000007
                 (ite a!4
                      #x0000000000000003
                      (ite a!5
                           #x0000000000000005
                           (ite a!6 #x0000000000000001 a!11)))))
      (a!14 (ite a!3
                 initial_caller_bytes
                 (ite a!4
                      initial_caller_bytes
                      (ite a!5
                           initial_caller_bytes
                           (ite a!6 initial_caller_bytes a!13))))))
  (or (distinct (or false) (or false))
      (and (not (or false)) (distinct (ite true a!2 #x0000000000000000) a!12))
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!14)))))))

(check-sat)
