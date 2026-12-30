(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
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
      (a!6 (not (bvule abi_word_3
                       (bvadd #x0000000001000000
                              (bvmul #xffffffffffffffff abi_word_2)))))
      (a!8 (bvule abi_word_4
                  (bvadd #x0000000001000000
                         (bvmul #xffffffffffffffff abi_word_2)
                         (bvmul #xffffffffffffffff abi_word_3))))
      (a!10 (not (and (= ((_ extract 63 25) abi_word_5)
                         #b000000000000000000000000000000000000000)
                      (bvule ((_ extract 24 0) abi_word_5)
                             #b1000000000000000000000000))))
      (a!12 (bvadd (bvmul abi_word_0 abi_word_2)
                   (bvmul abi_word_1 abi_word_3)
                   (bvmul #x0000000001000000 abi_word_4))))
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
      (a!9 (and (= ((_ extract 63 25) abi_word_0)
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
                (bvule abi_word_3
                       (bvadd #x0000000001000000
                              (bvmul #xffffffffffffffff abi_word_2)))
                (not a!8)))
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
                 (bvule abi_word_3
                        (bvadd #x0000000001000000
                               (bvmul #xffffffffffffffff abi_word_2)))
                 a!8
                 a!10))
      (a!13 (and (= ((_ extract 63 25) abi_word_0)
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
                 (bvule abi_word_3
                        (bvadd #x0000000001000000
                               (bvmul #xffffffffffffffff abi_word_2)))
                 a!8
                 (= ((_ extract 63 25) abi_word_5)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_5)
                        #b1000000000000000000000000)
                 (not (bvule (bvmul #x0000000001000000 abi_word_5) a!12))))
      (a!14 (not (bvule a!12
                        (bvadd #x0000000000ffffff
                               (bvmul #x0000000001000000 abi_word_5)))))
      (a!17 (and (= ((_ extract 63 25) abi_word_0)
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
                 (bvule abi_word_3
                        (bvadd #x0000000001000000
                               (bvmul #xffffffffffffffff abi_word_2)))
                 a!8
                 (= ((_ extract 63 25) abi_word_5)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_5)
                        #b1000000000000000000000000)
                 (bvule (bvmul #x0000000001000000 abi_word_5) a!12)
                 (bvule a!12
                        (bvadd #x0000000000ffffff
                               (bvmul #x0000000001000000 abi_word_5))))))
(let ((a!15 (and (= ((_ extract 63 25) abi_word_0)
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
                 (bvule abi_word_3
                        (bvadd #x0000000001000000
                               (bvmul #xffffffffffffffff abi_word_2)))
                 a!8
                 (= ((_ extract 63 25) abi_word_5)
                    #b000000000000000000000000000000000000000)
                 (bvule ((_ extract 24 0) abi_word_5)
                        #b1000000000000000000000000)
                 (bvule (bvmul #x0000000001000000 abi_word_5) a!12)
                 a!14))
      (a!18 (ite a!7
                 #x0000000000000000
                 (ite a!5
                      #x0000000000000000
                      (ite a!3
                           #x0000000000000000
                           (ite a!1 #x0000000000000000 #x0000000000000000)))))
      (a!22 (ite a!7
                 initial_caller_bytes
                 (ite a!5
                      initial_caller_bytes
                      (ite a!3
                           initial_caller_bytes
                           (ite a!1 initial_caller_bytes initial_caller_bytes))))))
(let ((a!16 (or a!1 a!3 a!5 a!7 a!9 a!11 a!13 a!15 false))
      (a!19 (ite a!15
                 #x0000000000000000
                 (ite a!13
                      #x0000000000000000
                      (ite a!11
                           #x0000000000000000
                           (ite a!9 #x0000000000000000 a!18)))))
      (a!20 (ite a!11
                 #x0000000000000000
                 (ite a!13
                      #x0000000000000000
                      (ite a!15
                           #x0000000000000000
                           (ite a!17 abi_word_5 #x0000000000000000)))))
      (a!23 (ite a!15
                 initial_caller_bytes
                 (ite a!13
                      initial_caller_bytes
                      (ite a!11
                           initial_caller_bytes
                           (ite a!9 initial_caller_bytes a!22)))))
      (a!24 (ite a!11
                 initial_caller_bytes
                 (ite a!13
                      initial_caller_bytes
                      (ite a!15
                           initial_caller_bytes
                           (ite a!17 initial_caller_bytes initial_caller_bytes))))))
(let ((a!21 (ite a!3
                 #x0000000000000000
                 (ite a!5
                      #x0000000000000000
                      (ite a!7
                           #x0000000000000000
                           (ite a!9 #x0000000000000000 a!20)))))
      (a!25 (ite a!3
                 initial_caller_bytes
                 (ite a!5
                      initial_caller_bytes
                      (ite a!7
                           initial_caller_bytes
                           (ite a!9 initial_caller_bytes a!24))))))
  (or (distinct a!16 (or a!15 a!13 a!11 a!9 a!7 a!5 a!3 a!1 false))
      (and (not a!16)
           (distinct (ite a!17 abi_word_5 a!19)
                     (ite a!1 #x0000000000000000 a!21)))
      (distinct (ite a!17 initial_caller_bytes a!23)
                (ite a!1 initial_caller_bytes a!25)))))))))

(check-sat)
