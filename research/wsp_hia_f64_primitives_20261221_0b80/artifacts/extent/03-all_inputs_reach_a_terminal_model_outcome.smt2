(declare-fun initial_rsp () (_ BitVec 64))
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
      (a!2 (and (bvule #x80000000 ((_ extract 31 0) abi_word_0))
                (not (= ((_ extract 31 0) abi_word_0) #x80000000))))
      (a!4 (or (not (= ((_ extract 31 4) abi_word_1) #x0000000))
               (bvule #x8 ((_ extract 3 0) abi_word_1))))
      (a!5 (and (bvule ((_ extract 31 0) abi_word_0)
                       ((_ extract 31 0) abi_word_1))
                (not (= ((_ extract 31 0) abi_word_1)
                        ((_ extract 31 0) abi_word_0)))))
      (a!7 (and (bvule ((_ extract 31 0) abi_word_0)
                       ((_ extract 31 0) abi_word_2))
                (not (= ((_ extract 31 0) abi_word_2)
                        ((_ extract 31 0) abi_word_0)))))
      (a!8 (or (not (= ((_ extract 31 4) abi_word_3) #x0000000))
               (bvule #x8 ((_ extract 3 0) abi_word_3))))
      (a!9 ((_ extract 63 32)
             (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                    (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!11 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_0))))
      (a!14 (bvadd #x0000000000000008
                   (bvmul #x0000000000000008
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!15 (bvule ((_ extract 31 0) abi_word_3)
                   (bvadd #x00000008
                          (bvmul #x00000008 ((_ extract 31 0) abi_word_4)))))
      (a!17 (bvadd #x0000000000000008
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3))))))
(let ((a!3 (= (bvor (ite a!1 #x0000000000000000 #x0000000000000001)
                    (ite a!2 #x0000000000000001 #x0000000000000000))
              #x0000000000000000))
      (a!6 (= (bvor (ite a!4 #x0000000000000000 #x0000000000000001)
                    (ite a!5 #x0000000000000001 #x0000000000000000))
              #x0000000000000000))
      (a!10 (or (not (= a!9 #x00000000))
                (bvule ((_ extract 31 0) abi_word_0)
                       (bvadd ((_ extract 31 0) abi_word_2)
                              ((_ extract 31 0) abi_word_3)))))
      (a!12 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_2)) a!11)))
      (a!16 (or (not (= ((_ extract 63 32) a!14) #x00000000)) a!15))
      (a!18 (= (bvmul #xfffffffffffffff8
                      (concat #x00000000 ((_ extract 31 0) abi_word_4)))
               a!17)))
(let ((a!13 (bvor (ite (bvule ((_ extract 31 0) abi_word_1)
                              ((_ extract 31 0) abi_word_2))
                       #x0000000000000000
                       #x0000000000000001)
                  (ite a!7 #x0000000000000001 #x0000000000000000)
                  (ite a!8 #x0000000000000000 #x0000000000000001)
                  (ite (= ((_ extract 2 0) abi_word_3) #b000)
                       #x0000000000000000
                       #x0000000000000001)
                  (ite (and a!10 a!12) #x0000000000000001 #x0000000000000000)))
      (a!19 (bvor (ite (= ((_ extract 31 0) abi_word_5) #x00000000)
                       #x0000000000000000
                       #x0000000000000001)
                  (ite (and a!16 (not a!18))
                       #x0000000000000001
                       #x0000000000000000))))
(let ((a!20 (or (and a!3
                     a!6
                     (= a!13 #x0000000000000000)
                     (= a!19 #x0000000000000000))
                (and a!3
                     a!6
                     (= a!13 #x0000000000000000)
                     (not (= a!19 #x0000000000000000)))
                (and a!3
                     a!6
                     (not (= a!13 #x0000000000000000))
                     (= a!19 #x0000000000000000))
                (and a!3
                     a!6
                     (not (= a!13 #x0000000000000000))
                     (not (= a!19 #x0000000000000000)))
                (and a!3
                     (not a!6)
                     (= a!13 #x0000000000000000)
                     (= a!19 #x0000000000000000))
                (and a!3
                     (not a!6)
                     (= a!13 #x0000000000000000)
                     (not (= a!19 #x0000000000000000)))
                (and a!3
                     (not a!6)
                     (not (= a!13 #x0000000000000000))
                     (= a!19 #x0000000000000000))
                (and a!3
                     (not a!6)
                     (not (= a!13 #x0000000000000000))
                     (not (= a!19 #x0000000000000000)))
                (and (not a!3)
                     a!6
                     (= a!13 #x0000000000000000)
                     (= a!19 #x0000000000000000))
                (and (not a!3)
                     a!6
                     (= a!13 #x0000000000000000)
                     (not (= a!19 #x0000000000000000)))
                (and (not a!3)
                     a!6
                     (not (= a!13 #x0000000000000000))
                     (= a!19 #x0000000000000000))
                (and (not a!3)
                     a!6
                     (not (= a!13 #x0000000000000000))
                     (not (= a!19 #x0000000000000000)))
                (and (not a!3)
                     (not a!6)
                     (= a!13 #x0000000000000000)
                     (= a!19 #x0000000000000000))
                (and (not a!3)
                     (not a!6)
                     (= a!13 #x0000000000000000)
                     (not (= a!19 #x0000000000000000)))
                (and (not a!3)
                     (not a!6)
                     (not (= a!13 #x0000000000000000))
                     (= a!19 #x0000000000000000))
                (and (not a!3)
                     (not a!6)
                     (not (= a!13 #x0000000000000000))
                     (not (= a!19 #x0000000000000000))))))
  (or (not (or true)) (not a!20)))))))

(check-sat)
