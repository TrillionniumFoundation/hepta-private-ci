"""Create only the official split identifiers and derived visual summaries, without captions."""
from pathlib import Path
import sys
import numpy as np

if __name__=='__main__':
    with np.load(Path(sys.argv[1])) as src:
        if len(src['images'])!=2304 or np.max(src['owners'])!=2303:
            raise ValueError('expected physically separated train and development data')
        np.savez_compressed(Path(sys.argv[2]),images=src['images'],image_ids=src['image_ids'])
