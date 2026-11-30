"""Prespecified original NumPy index panels; no data, model, or metrics input."""
import hashlib
import numpy as np


def pin(x):
    if not isinstance(x, np.ndarray) or x.dtype != np.dtype('<i8') or x.ndim != 1:
        raise ValueError('original one-dimensional NumPy <i8 indices')
    raw = np.ascontiguousarray(x).tobytes()
    return dict(shape=list(x.shape), dtype=x.dtype.str, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def make():
    rng = np.random.default_rng(127021)
    images = rng.choice(np.arange(6000, dtype='<i8'), 2048, replace=False)
    captions = images * 5 + rng.integers(0, 5, size=2048, dtype=np.int64)
    dev_images = np.arange(6000, 7000, dtype='<i8')
    dev_captions = dev_images * 5 + np.random.default_rng(341749).integers(0, 5, size=1000, dtype=np.int64)
    held_images = np.arange(7000, 8000, dtype='<i8')
    held_captions = np.arange(35000, 40000, dtype='<i8')
    panels = dict(TRAIN=[images, captions.copy(), captions.copy()],
                  DEV=[dev_images, dev_captions.copy(), dev_captions.copy()],
                  HELD=[held_images, held_captions.copy(), held_captions.copy()])
    if len(np.unique(images)) != 2048 or any(np.intersect1d(panels[a][0], panels[b][0]).size
            for a, b in [('TRAIN', 'DEV'), ('TRAIN', 'HELD'), ('DEV', 'HELD')]):
        raise ValueError('image-group panel overlap')
    for views in panels.values():
        for value in views:
            value.flags.writeable = False
    receipt = dict(schema='hepta-scalenet-prespecified-panels-v1',
        panels={name: [pin(x) for x in values] for name, values in panels.items()},
        image_groups_disjoint=True, train_rows_per_view=2048,
        dev_rows_per_view=1000, held_rows_by_view=[1000, 5000, 5000],
        held_is_previously_observed_historical_panel=True,
        source_preprocessing_reads_complete_data_before_selection=True,
        fresh_independent_confirmation_claimed=False)
    return panels, receipt
