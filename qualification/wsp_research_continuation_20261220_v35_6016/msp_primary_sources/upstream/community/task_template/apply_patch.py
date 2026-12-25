"""Fit a single readout weight from the calibration examples."""


def apply_patch(model, calib_data):
    x = calib_data["inputs"]
    y = calib_data["targets"]
    # Least squares through the origin on the active ReLU feature.
    h = [max(t, 0) for t in x]
    model.positive = sum(a * b for a, b in zip(h, y)) / sum(a * a for a in h)
    return model
