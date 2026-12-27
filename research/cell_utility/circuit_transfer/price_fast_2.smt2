(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun native_register_15 () (_ BitVec 64))
(declare-fun native_register_14 () (_ BitVec 64))
(declare-fun native_register_13 () (_ BitVec 64))
(declare-fun native_register_12 () (_ BitVec 64))
(declare-fun native_register_5 () (_ BitVec 64))
(declare-fun native_register_3 () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (and true
                (distinct (bvand (bvadd #xffffffffffffffb8 initial_rsp)
                                 #x000000000000000f)
                          #x0000000000000000)))
      (a!2 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))))
      (a!4 (bvadd (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!6 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!7 (bvadd (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))
                  (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!9 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!10 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_2))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!12 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!13 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!14 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!16 (not (and (= (bvadd #x0000000000000008 initial_rsp)
                         (bvadd initial_rsp #x0000000000000008))
                      (= native_register_3 native_register_3)
                      (= native_register_5 native_register_5)
                      (= native_register_12 native_register_12)
                      (= native_register_13 native_register_13)
                      (= native_register_14 native_register_14)
                      (= native_register_15 native_register_15))))
      (a!18 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!19 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!22 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!23 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_1))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!25 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!26 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!31 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!34 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))))
      (a!35 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!39 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
(let ((a!3 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                  a!2))
      (a!5 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!4)))
      (a!8 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!7)))
      (a!11 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!10)))
      (a!15 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_2)))
               a!14))
      (a!20 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!19))
      (a!24 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!23)))
      (a!27 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_1)))
               a!26))
      (a!30 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   a!2))
      (a!32 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!31)))
      (a!36 (= (bvmul #xfffffffffffffffe
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!35))
      (a!38 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   a!2))
      (a!40 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!39))))
(let ((a!17 (and (not (and a!3 a!5))
                 (not (and a!6 a!8))
                 (not (and a!9 a!11))
                 (not (and (bvule a!12 a!13) (not a!15)))
                 a!16))
      (a!21 (and (not (and a!3 a!5))
                 (not (and a!6 a!8))
                 a!9
                 a!11
                 (not (and (bvule a!12 a!18) (not a!20)))
                 a!16))
      (a!28 (and (not (and a!3 a!5))
                 a!6
                 a!8
                 (not (and a!22 a!24))
                 (not (and (bvule a!12 a!25) (not a!27)))
                 a!16))
      (a!29 (and (not (and a!3 a!5))
                 a!6
                 a!8
                 a!22
                 a!24
                 (not (and (bvule a!12 a!18) (not a!20)))
                 a!16))
      (a!33 (and a!3
                 a!5
                 (not (and a!6 a!8))
                 (not (and a!30 a!32))
                 (not (and (bvule a!12 a!13) (not a!15)))
                 a!16))
      (a!37 (and a!3
                 a!5
                 (not (and a!6 a!8))
                 a!30
                 a!32
                 (not (and (bvule a!12 a!34) (not a!36)))
                 a!16))
      (a!41 (and a!3
                 a!5
                 a!6
                 a!8
                 (not (and a!38 a!40))
                 (not (and (bvule a!12 a!25) (not a!27)))
                 a!16))
      (a!42 (and a!3
                 a!5
                 a!6
                 a!8
                 a!38
                 a!40
                 (not (and (bvule a!12 a!34) (not a!36)))
                 a!16)))
  (or a!1
      a!17
      (and (not (and a!3 a!5))
           (not (and a!6 a!8))
           (not (and a!9 a!11))
           (bvule a!12 a!13)
           (not a!15)
           a!16)
      a!21
      (and (not (and a!3 a!5))
           (not (and a!6 a!8))
           a!9
           a!11
           (bvule a!12 a!18)
           (not a!20)
           a!16)
      a!28
      (and (not (and a!3 a!5))
           a!6
           a!8
           (not (and a!22 a!24))
           (bvule a!12 a!25)
           (not a!27)
           a!16)
      a!29
      (and (not (and a!3 a!5))
           a!6
           a!8
           a!22
           a!24
           (bvule a!12 a!18)
           (not a!20)
           a!16)
      a!33
      (and a!3
           a!5
           (not (and a!6 a!8))
           (not (and a!30 a!32))
           (bvule a!12 a!13)
           (not a!15)
           a!16)
      a!37
      (and a!3
           a!5
           (not (and a!6 a!8))
           a!30
           a!32
           (bvule a!12 a!34)
           (not a!36)
           a!16)
      a!41
      (and a!3
           a!5
           a!6
           a!8
           (not (and a!38 a!40))
           (bvule a!12 a!25)
           (not a!27)
           a!16)
      a!42
      (and a!3 a!5 a!6 a!8 a!38 a!40 (bvule a!12 a!34) (not a!36) a!16)
      false)))))

(check-sat)
