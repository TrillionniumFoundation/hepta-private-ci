; benchmark generated from python API
(set-info :status unknown)
(declare-fun abi_word_0 () (_ BitVec 64))
(assert
 (let ((?x11 (concat (_ bv0 32) ((_ extract 63 32) abi_word_0))))
(or (and (distinct ?x11 ?x11) true) (not true))))
(check-sat)
