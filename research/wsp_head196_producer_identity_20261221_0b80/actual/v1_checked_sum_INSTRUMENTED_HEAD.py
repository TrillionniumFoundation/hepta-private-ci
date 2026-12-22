out = capture('w2_dot', checked_mm(n['w2'], capture('hidden', np.tanh(capture('preactivation', capture('w1_dot', checked_mm(n['w1'], np.r_[pub, mass, bank])) + n['b1']))))) + n['b2']
