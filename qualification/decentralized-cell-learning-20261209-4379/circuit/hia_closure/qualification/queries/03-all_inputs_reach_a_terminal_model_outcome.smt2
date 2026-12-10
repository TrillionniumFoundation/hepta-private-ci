(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (or (not (= ((_ extract 7 1) abi_word_2) #b0000000))
               (= ((_ extract 0 0) abi_word_2) #b1)))
      (a!3 (bvadd (bvmul #x0000000000000002
                         (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))))
      (a!4 (bvule #b110
                  (bvadd (bvmul #b010 ((_ extract 2 0) abi_word_0))
                         ((_ extract 2 0) abi_word_1))))
      (a!6 (bvadd #x0000000000000006
                  (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!11 (bvule #xc
                   (bvadd (bvmul #x2 ((_ extract 3 0) abi_word_0))
                          ((_ extract 3 0) abi_word_1))))
      (a!13 (bvadd #x000000000000000c
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1))))))
(let ((a!2 (ite (or (not a!1) (= ((_ extract 7 0) abi_word_2) #x01))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (or (not (= ((_ extract 63 3) a!3)
                       #b0000000000000000000000000000000000000000000000000000000000000))
               a!4))
      (a!7 (= (bvmul #x0000000000000002
                     (concat #x00000000 ((_ extract 31 0) abi_word_0)))
              a!6))
      (a!12 (or (not (= ((_ extract 63 4) a!3) #x000000000000000)) a!11))
      (a!14 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!13)))
(let ((a!8 (bvor a!2
                 (ite (or (not a!5) a!7) #xfffffffffffffffe #xffffffffffffffff)))
      (a!15 (bvor a!2
                  (ite (or (not a!12) a!14)
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!9 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                (= (bvnot a!8) #x0000000000000000)))
      (a!10 (and (not (= ((_ extract 7 0) abi_word_2) #x00))
                 (not (= (bvnot a!8) #x0000000000000000))))
      (a!16 (and (= ((_ extract 7 0) abi_word_2) #x00)
                 (not (= (bvnot a!15) #x0000000000000000)))))
(let ((a!17 (or a!9
                a!10
                (and (= ((_ extract 7 0) abi_word_2) #x00)
                     (= (bvnot a!15) #x0000000000000000))
                a!16)))
  (or (not (or true)) (not a!17))))))))

(check-sat)
