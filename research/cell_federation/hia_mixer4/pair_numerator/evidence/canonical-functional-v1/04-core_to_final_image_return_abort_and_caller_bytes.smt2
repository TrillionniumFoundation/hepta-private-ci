(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (not (and (= ((_ extract 63 25) abi_word_0)
                        #b000000000000000000000000000000000000000)
                     (bvule ((_ extract 24 0) abi_word_0)
                            #b1000000000000000000000000))))
      (a!2 (not (and (= ((_ extract 63 25) abi_word_1)
                        #b000000000000000000000000000000000000000)
                     (bvule ((_ extract 24 0) abi_word_1)
                            #b1000000000000000000000000))))
      (a!4 (not (and (= ((_ extract 63 25) abi_word_2)
                        #b000000000000000000000000000000000000000)
                     (bvule ((_ extract 24 0) abi_word_2)
                            #b1000000000000000000000000))))
      (a!6 (not (and (= ((_ extract 63 25) abi_word_3)
                        #b000000000000000000000000000000000000000)
                     (bvule ((_ extract 24 0) abi_word_3)
                            #b1000000000000000000000000))))
      (a!8 (and (= ((_ extract 63 25) abi_word_0)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_0)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_1)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_1)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_2)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_2)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_3)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_3)
                       #b1000000000000000000000000)
                (not (bvule abi_word_0 (bvadd abi_word_0 abi_word_1)))))
      (a!9 (and (= ((_ extract 63 25) (bvadd abi_word_0 abi_word_1))
                   #b000000000000000000000000000000000000000)
                (bvule (bvadd ((_ extract 24 0) abi_word_0)
                              ((_ extract 24 0) abi_word_1))
                       #b1000000000000000000000000)))
      (a!11 (and (= ((_ extract 63 25) abi_word_0)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_0)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_1)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_1)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_2)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_2)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_3)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_3)
                        #b1000000000000000000000000)
                 (bvule abi_word_0 (bvadd abi_word_0 abi_word_1))
                 (= ((_ extract 63 25) (bvadd abi_word_0 abi_word_1))
                    #b000000000000000000000000000000000000000)
                 (bvule (bvadd ((_ extract 24 0) abi_word_0)
                               ((_ extract 24 0) abi_word_1))
                        #b1000000000000000000000000))))
(let ((a!3 (and (= ((_ extract 63 25) abi_word_0)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_0)
                       #b1000000000000000000000000)
                a!2))
      (a!5 (and (= ((_ extract 63 25) abi_word_0)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_0)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_1)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_1)
                       #b1000000000000000000000000)
                a!4))
      (a!7 (and (= ((_ extract 63 25) abi_word_0)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_0)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_1)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_1)
                       #b1000000000000000000000000)
                (= ((_ extract 63 25) abi_word_2)
                   #b000000000000000000000000000000000000000)
                (bvule ((_ extract 24 0) abi_word_2)
                       #b1000000000000000000000000)
                a!6))
      (a!10 (and (= ((_ extract 63 25) abi_word_0)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_0)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_1)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_1)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_2)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_2)
                        #b1000000000000000000000000)
                 (= ((_ extract 63 25) abi_word_3)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_3)
                        #b1000000000000000000000000)
                 (bvule abi_word_0 (bvadd abi_word_0 abi_word_1))
                 (not a!9))))
(let ((a!12 (ite a!7
                 #x0000000000000000
                 (ite a!5
                      #x0000000000000000
                      (ite a!3
                           #x0000000000000000
                           (ite a!1 #x0000000000000000 #x0000000000000000)))))
      (a!13 (ite a!10
                 #x0000000000000000
                 (ite a!11
                      (bvadd (bvmul abi_word_0 abi_word_2)
                             (bvmul abi_word_1 abi_word_3))
                      #x0000000000000000)))
      (a!16 (ite a!7
                 initial_caller_bytes
                 (ite a!5
                      initial_caller_bytes
                      (ite a!3
                           initial_caller_bytes
                           (ite a!1 initial_caller_bytes initial_caller_bytes)))))
      (a!17 (ite a!7
                 initial_caller_bytes
                 (ite a!8
                      initial_caller_bytes
                      (ite a!10
                           initial_caller_bytes
                           (ite a!11 initial_caller_bytes initial_caller_bytes))))))
(let ((a!14 (ite a!3
                 #x0000000000000000
                 (ite a!5
                      #x0000000000000000
                      (ite a!7
                           #x0000000000000000
                           (ite a!8 #x0000000000000000 a!13)))))
      (a!18 (distinct (ite a!11
                           initial_caller_bytes
                           (ite a!10
                                initial_caller_bytes
                                (ite a!8 initial_caller_bytes a!16)))
                      (ite a!1
                           initial_caller_bytes
                           (ite a!3
                                initial_caller_bytes
                                (ite a!5 initial_caller_bytes a!17))))))
(let ((a!15 (distinct (ite a!11
                           (bvadd (bvmul abi_word_0 abi_word_2)
                                  (bvmul abi_word_1 abi_word_3))
                           (ite a!10
                                #x0000000000000000
                                (ite a!8 #x0000000000000000 a!12)))
                      (ite a!1 #x0000000000000000 a!14))))
  (or (distinct (or a!1 a!3 a!5 a!7 a!8 a!10 false)
                (or a!10 a!8 a!7 a!5 a!3 a!1 false))
      (and (not (or a!1 a!3 a!5 a!7 a!8 a!10 false)) a!15)
      a!18)))))))

(check-sat)
