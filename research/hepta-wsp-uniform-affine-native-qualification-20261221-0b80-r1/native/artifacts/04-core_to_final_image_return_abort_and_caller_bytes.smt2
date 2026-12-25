(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd #x0000000000800000
                  (bvmul #x00000000007ffff9
                         (concat #x00000000 ((_ extract 31 0) abi_word_0)))))
      (a!3 (or (not (= ((_ extract 31 24) abi_word_0) #x00))
               (bvule #x800000 ((_ extract 23 0) abi_word_0)))))
(let ((a!2 (ite (and (= ((_ extract 31 24) abi_word_0) #x00)
                     (bvule ((_ extract 23 0) abi_word_0) #x800000))
                a!1
                #x0000400000000000))
      (a!4 (not (or (not a!3) (= ((_ extract 31 0) abi_word_0) #x00800000)))))
(let ((a!5 (ite (or (not a!3) (= ((_ extract 31 0) abi_word_0) #x00800000))
                a!1
                (ite a!4 #x0000400000000000 #x0000000000000000)))
      (a!6 (ite (or (not a!3) (= ((_ extract 31 0) abi_word_0) #x00800000))
                initial_caller_bytes
                (ite a!4 initial_caller_bytes initial_caller_bytes))))
  (or (distinct (or false) (or false))
      (and (not (or false)) (distinct (ite true a!2 #x0000000000000000) a!5))
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!6))))))

(check-sat)
