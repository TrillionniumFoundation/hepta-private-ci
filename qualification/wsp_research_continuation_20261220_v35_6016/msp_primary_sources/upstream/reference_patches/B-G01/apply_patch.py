"""Nonblind reference witness. Never used as a real editor submission."""
def apply_patch(model, calib_data):
    model.route.enabled = True
    return model
