(declare-fun initial_rsp () (_ BitVec 64))
(declare-fun initial_caller_bytes () (Array (_ BitVec 64) (_ BitVec 8)))
(declare-fun abi_word_5 () (_ BitVec 64))
(declare-fun abi_word_4 () (_ BitVec 64))
(declare-fun abi_word_3 () (_ BitVec 64))
(declare-fun abi_word_2 () (_ BitVec 64))
(declare-fun abi_word_0 () (_ BitVec 64))
(declare-fun abi_word_1 () (_ BitVec 64))
(assert (bvuge initial_rsp #x0000000000004000))
(assert (bvule initial_rsp #xfffffffffffffff0))
(assert (= (bvand initial_rsp #x000000000000000f) #x0000000000000008))
(assert (let ((a!1 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                  (concat #x00000000 ((_ extract 31 0) abi_word_1))
                  (concat #x00000000 ((_ extract 31 0) abi_word_2))))
      (a!4 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                         (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                         (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!6 (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_3))
                  (concat #x00000000 ((_ extract 31 0) abi_word_4))
                  (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!10 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!12 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!13 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_2))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))))
      (a!16 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!18 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))))
      (a!19 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_1)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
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
      (a!33 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_2)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
      (a!34 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))
                   (concat #x00000000 ((_ extract 31 0) abi_word_5))))
      (a!38 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!39 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_1))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!41 (bvadd (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_0)))
                   (bvmul #x0000000000000002
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!42 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3))
                   (concat #x00000000 ((_ extract 31 0) abi_word_4))))
      (a!48 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!49 (bvadd (bvmul #xffffffffffffffff
                          (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                   (concat #x00000000 ((_ extract 31 0) abi_word_2))
                   (concat #x00000000 ((_ extract 31 0) abi_word_3)))))
(let ((a!2 (bvule a!1
                  (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))))
      (a!5 (ite a!4
                (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                       (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                       (concat #x00000000 ((_ extract 31 0) abi_word_4)))))
      (a!9 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                         (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                  a!1))
      (a!11 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!10)))
      (a!14 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_1)) a!13)))
      (a!15 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_1))
                          (concat #x00000000 ((_ extract 31 0) abi_word_4)))
                   a!1))
      (a!17 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!16)))
      (a!20 (= (bvmul #xfffffffffffffffe
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!19))
      (a!25 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_1)))
               a!24))
      (a!28 (bvule (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_2))
                          (concat #x00000000 ((_ extract 31 0) abi_word_3)))
                   a!1))
      (a!30 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!29)))
      (a!35 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_2)))
               a!34))
      (a!40 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!39)))
      (a!43 (= (bvmul #x0000000000000002
                      (concat #x00000000 ((_ extract 31 0) abi_word_0)))
               a!42))
      (a!50 (not (= (concat #x00000000 ((_ extract 31 0) abi_word_0)) a!49))))
(let ((a!3 (ite a!2
                (bvadd (concat #x00000000 ((_ extract 31 0) abi_word_0))
                       (concat #x00000000 ((_ extract 31 0) abi_word_5)))
                a!1))
      (a!21 (and a!9 a!11 a!12 a!14 a!15 a!17 (bvule a!6 a!18) (not a!20)))
      (a!22 (and a!9
                 a!11
                 a!12
                 a!14
                 a!15
                 a!17
                 (not (and (bvule a!6 a!18) (not a!20)))))
      (a!26 (and a!9
                 a!11
                 a!12
                 a!14
                 (not (and a!15 a!17))
                 (bvule a!6 a!23)
                 (not a!25)))
      (a!27 (and a!9
                 a!11
                 a!12
                 a!14
                 (not (and a!15 a!17))
                 (not (and (bvule a!6 a!23) (not a!25)))))
      (a!31 (and a!9
                 a!11
                 (not (and a!12 a!14))
                 a!28
                 a!30
                 (bvule a!6 a!18)
                 (not a!20)))
      (a!32 (and a!9
                 a!11
                 (not (and a!12 a!14))
                 a!28
                 a!30
                 (not (and (bvule a!6 a!18) (not a!20)))))
      (a!36 (and a!9
                 a!11
                 (not (and a!12 a!14))
                 (not (and a!28 a!30))
                 (bvule a!6 a!33)
                 (not a!35)))
      (a!37 (and a!9
                 a!11
                 (not (and a!12 a!14))
                 (not (and a!28 a!30))
                 (not (and (bvule a!6 a!33) (not a!35)))))
      (a!44 (and (not (and a!9 a!11))
                 a!12
                 a!14
                 a!38
                 a!40
                 (bvule a!6 a!41)
                 (not a!43)))
      (a!45 (and (not (and a!9 a!11))
                 a!12
                 a!14
                 a!38
                 a!40
                 (not (and (bvule a!6 a!41) (not a!43)))))
      (a!46 (and (not (and a!9 a!11))
                 a!12
                 a!14
                 (not (and a!38 a!40))
                 (bvule a!6 a!23)
                 (not a!25)))
      (a!47 (and (not (and a!9 a!11))
                 a!12
                 a!14
                 (not (and a!38 a!40))
                 (not (and (bvule a!6 a!23) (not a!25)))))
      (a!51 (and (not (and a!9 a!11))
                 (not (and a!12 a!14))
                 a!48
                 a!50
                 (bvule a!6 a!41)
                 (not a!43)))
      (a!52 (and (not (and a!9 a!11))
                 (not (and a!12 a!14))
                 a!48
                 a!50
                 (not (and (bvule a!6 a!41) (not a!43)))))
      (a!53 (and (not (and a!9 a!11))
                 (not (and a!12 a!14))
                 (not (and a!48 a!50))
                 (bvule a!6 a!33)
                 (not a!35)))
      (a!54 (and (not (and a!9 a!11))
                 (not (and a!12 a!14))
                 (not (and a!48 a!50))
                 (not (and (bvule a!6 a!33) (not a!35))))))
(let ((a!7 (bvule (bvmul #x0000000000000002 (ite (bvule a!3 a!5) a!5 a!3)) a!6))
      (a!55 (ite a!51
                 a!41
                 (ite a!52
                      a!6
                      (ite a!53 a!33 (ite a!54 a!6 #x0000000000000000)))))
      (a!59 (ite a!51
                 initial_caller_bytes
                 (ite a!52
                      initial_caller_bytes
                      (ite a!53
                           initial_caller_bytes
                           (ite a!54 initial_caller_bytes initial_caller_bytes))))))
(let ((a!8 (ite a!7
                a!6
                (bvmul #x0000000000000002 (ite (bvule a!3 a!5) a!5 a!3))))
      (a!56 (ite a!44 a!41 (ite a!45 a!6 (ite a!46 a!23 (ite a!47 a!6 a!55)))))
      (a!60 (ite a!44
                 initial_caller_bytes
                 (ite a!45
                      initial_caller_bytes
                      (ite a!46
                           initial_caller_bytes
                           (ite a!47 initial_caller_bytes a!59))))))
(let ((a!57 (ite a!31 a!18 (ite a!32 a!6 (ite a!36 a!33 (ite a!37 a!6 a!56)))))
      (a!61 (ite a!31
                 initial_caller_bytes
                 (ite a!32
                      initial_caller_bytes
                      (ite a!36
                           initial_caller_bytes
                           (ite a!37 initial_caller_bytes a!60))))))
(let ((a!58 (ite a!21 a!18 (ite a!22 a!6 (ite a!26 a!23 (ite a!27 a!6 a!57)))))
      (a!62 (ite a!21
                 initial_caller_bytes
                 (ite a!22
                      initial_caller_bytes
                      (ite a!26
                           initial_caller_bytes
                           (ite a!27 initial_caller_bytes a!61))))))
  (or (distinct (or false) (or false))
      (and (not (or false)) (distinct (ite true a!8 #x0000000000000000) a!58))
      (distinct (ite true initial_caller_bytes initial_caller_bytes) a!62))))))))))

(check-sat)
