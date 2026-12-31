; benchmark generated from python API
(set-info :status unknown)
(declare-fun input_x () (_ BitVec 64))
(declare-fun initial_zf () Bool)
(assert
 (let ((?x28 (ite (= ((_ extract 63 32) input_x) (_ bv0 32)) (_ bv1 64) (_ bv0 64))))
(let ((?x74 (concat (_ bv0 56) (ite initial_zf (_ bv1 8) (_ bv0 8)))))
(and (distinct ?x74 ?x28) true))))
(check-sat)
