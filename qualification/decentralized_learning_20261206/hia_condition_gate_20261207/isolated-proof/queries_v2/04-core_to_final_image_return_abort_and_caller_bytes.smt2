(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (ite (and (= ((_ extract 63 63) abi_word_2) #b0)
                     (bvule ((_ extract 62 0) abi_word_2)
                            #b111101000010010000000000000000000000000000000000000000000000000))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!3 (ite (and (= ((_ extract 63 62) abi_word_2) #b00)
                     (bvule ((_ extract 61 0) abi_word_2)
                            #b10000010001101010101010101010101010101010101010101010101010101))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!5 (ite (and (= ((_ extract 63 59) abi_word_2) #b00000)
                     (bvule ((_ extract 58 0) abi_word_2)
                            #b11110000011000100111011000100111011000100111011000100111011))
                #xfffffffffffffffe
                #xffffffffffffffff))
      (a!8 (or (not (= ((_ extract 63 63) abi_word_2) #b0))
               (bvule #b111101000010010000000000000000000000000000000000000000000000000
                      ((_ extract 62 0) abi_word_2))))
      (a!10 (or (not (= ((_ extract 63 62) abi_word_2) #b00))
                (bvule #b10000010001101010101010101010101010101010101010101010101010101
                       ((_ extract 61 0) abi_word_2))))
      (a!12 (or (not (= ((_ extract 63 59) abi_word_2) #b00000))
                (bvule #b11110000011000100111011000100111011000100111011000100111011
                       ((_ extract 58 0) abi_word_2)))))
(let ((a!2 (bvnot (bvor (ite (= abi_word_0 #x0000000000000004)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        a!1)))
      (a!4 (bvnot (bvor (ite (= abi_word_0 #x000000000000000f)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        a!3)))
      (a!6 (bvnot (bvor (ite (= abi_word_0 #x0000000000000041)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        a!5)))
      (a!9 (bvor (ite (= abi_word_0 #x0000000000000004)
                      #xfffffffffffffffe
                      #xffffffffffffffff)
                 (ite (or (not a!8) (= abi_word_2 #x7a12000000000000))
                      #xfffffffffffffffe
                      #xffffffffffffffff)))
      (a!11 (bvor (ite (= abi_word_0 #x000000000000000f)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!10) (= abi_word_2 #x208d555555555555))
                       #xfffffffffffffffe
                       #xffffffffffffffff)))
      (a!13 (bvor (ite (= abi_word_0 #x0000000000000041)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (or (not a!12) (= abi_word_2 #x078313b13b13b13b))
                       #xfffffffffffffffe
                       #xffffffffffffffff))))
(let ((a!7 (bvnot (bvor (ite (= abi_word_3 #x0000000000200000)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        (ite (= abi_word_1 #x0000000000000000)
                             #xfffffffffffffffe
                             #xffffffffffffffff)
                        (bvnot (bvor a!2 a!4 a!6)))))
      (a!14 (bvor (ite (= abi_word_3 #x0000000000200000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (ite (= abi_word_1 #x0000000000000000)
                       #xfffffffffffffffe
                       #xffffffffffffffff)
                  (bvnot (bvor (bvnot a!9) (bvnot a!11) (bvnot a!13)))
                  #xfffffffffffffffe)))
(let ((a!15 (and (not (or false))
                 (distinct (ite true a!7 #x0000000000000000)
                           (ite true (bvnot a!14) #x0000000000000000)))))
  (or (distinct (or false) (or false))
      a!15
      (distinct (ite true initial_caller_bytes initial_caller_bytes)
                (ite true initial_caller_bytes initial_caller_bytes))))))))

(check-sat)
