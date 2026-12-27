"""Fixed-seed label data; the editor never receives the label teacher."""

import numpy as np

from .population import raw_features


def make_seed(seed, protocol, ledger):
    dimensions = protocol["dimensions"]
    d, n = dimensions["input"], dimensions["edit_examples"]
    m, classes = 4 * dimensions["populations"], dimensions["classes"]

    def rng(name):
        return np.random.default_rng(np.random.SeedSequence(
            [seed, protocol["data"]["streams"][name]]))

    def orthogonal_columns(matrix):
        ledger.count("data_qr_calls")
        q, r = np.linalg.qr(matrix, mode="reduced")
        return q * np.where(np.diag(r) < 0, -1.0, 1.0)

    with ledger.measure("data_and_teacher_construction"):
        ledger.count("seed_data_constructions")
        inputs = rng("edit_inputs").normal(size=(d, n))
        heldout = rng("heldout_inputs").normal(size=(d, dimensions["heldout_examples"]))
        teacher = rng("label_teacher").normal(0, 1 / np.sqrt(d), (classes, d))
        labels = np.argmax(teacher @ inputs, axis=0)
        heldout_labels = np.argmax(teacher @ heldout, axis=0)
        encoder = rng("encoder").normal(0, 0.04 / np.sqrt(d), (m, d))
        readout = 20 * orthogonal_columns(rng("readout").normal(size=(m, classes))).T
        basis = orthogonal_columns(rng("protected_basis").normal(
            size=(d, dimensions["protected_rank"])))
        ledger.count("center_population_forward_calls")
        ledger.count("center_population_forward_vectors", dimensions["populations"])
        center, _ = raw_features(np.zeros((m, 1)), protocol)
        bias = -(readout @ center[:, 0])
        cases = []
        for name in protocol["cases"]:
            current_inputs, current_labels = inputs.copy(), labels.copy()
            current_readout, current_bias = readout.copy(), bias.copy()
            current_heldout_labels = heldout_labels.copy()
            protected = basis.copy() if name in ("protected_rank8", "protected_collision") else np.zeros((d, 0))
            mode = "orthogonal_pseudoinverse"
            if name == "duplicate_conflict":
                current_inputs[:, 1] = current_inputs[:, 0]
                current_labels[1] = (current_labels[0] + 1) % classes
            elif name == "protected_collision":
                current_inputs[:, 0] = basis[:, 0]
                current_labels[0] = np.argmax(teacher @ current_inputs[:, 0])
            elif name == "normalized_overcomplete":
                count = dimensions["overcomplete_classes"]
                wide_teacher = rng("overcomplete_teacher").normal(0, 1 / np.sqrt(d), (count, d))
                current_labels = np.argmax(wide_teacher @ current_inputs, axis=0)
                current_heldout_labels = np.argmax(wide_teacher @ heldout, axis=0)
                unnormalized = rng("overcomplete_readout").normal(size=(count, m))
                current_readout = 20 * unnormalized / np.linalg.norm(unnormalized, axis=1)[:, None]
                current_bias = -(current_readout @ center[:, 0])
                ledger.count("readout_row_normalizations", count)
                ledger.count("teacher_label_examples", n + heldout.shape[1])
                mode = "equal_norm_rows"
            elif name not in ("full_rank", "protected_rank8"):
                raise ValueError("unknown case")
            cases.append({"name": name, "target_mode": mode, "A": encoder.copy(),
                          "B": current_readout, "b": current_bias, "X": current_inputs,
                          "y": current_labels, "Q": protected, "heldout_X": heldout.copy(),
                          "heldout_y": current_heldout_labels})
        ledger.count("teacher_label_examples", n + heldout.shape[1] + 1)
    return cases
