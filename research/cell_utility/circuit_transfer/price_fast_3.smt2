(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))))
      (a!3 (bvadd (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!5 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!6 (bvadd (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))
                  (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!8 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!9 (bvadd (bvmul #xffffffffffffffff
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))
                  (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!11 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!12 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!13 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!16 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!17 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!20 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!21 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_1))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!23 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!24 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!29 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!32 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))))
      (a!33 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!37 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
(let ((a!2 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                  a!1))
      (a!4 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!3)))
      (a!7 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!6)))
      (a!10 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!9)))
      (a!14 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_2)))
               a!13))
      (a!18 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!17))
      (a!22 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!21)))
      (a!25 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_1)))
               a!24))
      (a!28 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   a!1))
      (a!30 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!29)))
      (a!34 (= (bvmul #xfffffffffffffffe
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!33))
      (a!36 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   a!1))
      (a!38 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!37))))
(let ((a!15 (and (not (and a!2 a!4))
                 (not (and a!5 a!7))
                 (not (and a!8 a!10))
                 (not (and (bvule a!11 a!12) (not a!14)))))
      (a!19 (and (not (and a!2 a!4))
                 (not (and a!5 a!7))
                 a!8
                 a!10
                 (not (and (bvule a!11 a!16) (not a!18)))))
      (a!26 (and (not (and a!2 a!4))
                 a!5
                 a!7
                 (not (and a!20 a!22))
                 (not (and (bvule a!11 a!23) (not a!25)))))
      (a!27 (and (not (and a!2 a!4))
                 a!5
                 a!7
                 a!20
                 a!22
                 (not (and (bvule a!11 a!16) (not a!18)))))
      (a!31 (and a!2
                 a!4
                 (not (and a!5 a!7))
                 (not (and a!28 a!30))
                 (not (and (bvule a!11 a!12) (not a!14)))))
      (a!35 (and a!2
                 a!4
                 (not (and a!5 a!7))
                 a!28
                 a!30
                 (not (and (bvule a!11 a!32) (not a!34)))))
      (a!39 (and a!2
                 a!4
                 a!5
                 a!7
                 (not (and a!36 a!38))
                 (not (and (bvule a!11 a!23) (not a!25)))))
      (a!40 (and a!2
                 a!4
                 a!5
                 a!7
                 a!36
                 a!38
                 (not (and (bvule a!11 a!32) (not a!34))))))
(let ((a!41 (or a!15
                (and (not (and a!2 a!4))
                     (not (and a!5 a!7))
                     (not (and a!8 a!10))
                     (bvule a!11 a!12)
                     (not a!14))
                a!19
                (and (not (and a!2 a!4))
                     (not (and a!5 a!7))
                     a!8
                     a!10
                     (bvule a!11 a!16)
                     (not a!18))
                a!26
                (and (not (and a!2 a!4))
                     a!5
                     a!7
                     (not (and a!20 a!22))
                     (bvule a!11 a!23)
                     (not a!25))
                a!27
                (and (not (and a!2 a!4))
                     a!5
                     a!7
                     a!20
                     a!22
                     (bvule a!11 a!16)
                     (not a!18))
                a!31
                (and a!2
                     a!4
                     (not (and a!5 a!7))
                     (not (and a!28 a!30))
                     (bvule a!11 a!12)
                     (not a!14))
                a!35
                (and a!2
                     a!4
                     (not (and a!5 a!7))
                     a!28
                     a!30
                     (bvule a!11 a!32)
                     (not a!34))
                a!39
                (and a!2
                     a!4
                     a!5
                     a!7
                     (not (and a!36 a!38))
                     (bvule a!11 a!23)
                     (not a!25))
                a!40
                (and a!2 a!4 a!5 a!7 a!36 a!38 (bvule a!11 a!32) (not a!34)))))
  (or (not (or true)) (not a!41)))))))

(check-sat)
