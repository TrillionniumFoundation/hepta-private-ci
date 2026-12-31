(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvule (bvmul (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                  (bvmul (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_1)))))
      (a!2 (= (bvmul (concat #x00000000 ((_ extract 31 0) abi_word_0))
                     (concat #x00000000 ((_ extract 31 0) abi_word_1)))
              (bvmul (concat #x00000000 ((_ extract 31 0) abi_word_2))
                     (concat #x00000000 ((_ extract 31 0) abi_word_3))))))
(let ((a!3 (ite (and (not a!2) (not a!1))
                #x0000000000000000
                (ite (and (not a!2) a!1) #x0000000000000002 #x0000000000000000)))
      (a!5 (ite (and (not a!2) (not a!1))
                initial_caller_bytes
                (ite (and (not a!2) a!1)
                     initial_caller_bytes
                     initial_caller_bytes))))
(let ((a!4 (distinct (ite true
                          (ite a!1
                               (ite a!2 #x0000000000000001 #x0000000000000002)
                               #x0000000000000000)
                          #x0000000000000000)
                     (ite (and a!2 (not a!1))
                          #x0000000000000000
                          (ite (and a!2 a!1) #x0000000000000001 a!3))))
      (a!6 (distinct (ite true initial_caller_bytes initial_caller_bytes)
                     (ite (and a!2 (not a!1))
                          initial_caller_bytes
                          (ite (and a!2 a!1) initial_caller_bytes a!5)))))
  (or (distinct (or false) (or false)) (and (not (or false)) a!4) a!6)))))

(check-sat)
