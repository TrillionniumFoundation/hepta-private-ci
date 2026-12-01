"""Provider-only transport around the byte-frozen cloud confirmation controller."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback
import zipfile

INPUT = Path('/content/hepta_neuron3fa_confirmb_8f08d17f9262fc50.inputs.zip')
INPUT_SHA = '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967'
PART_SIZE = 16*1024*1024
PARTS = 8


class SplitWriter(io.RawIOBase):
    def __init__(self, output):
        self.output = output
        self.position = 0
        self.digest = hashlib.sha256()
        self.handle = None
        self.part = -1

    def writable(self):
        return True

    def seekable(self):
        return False

    def tell(self):
        return self.position

    def write(self, data):
        total = len(data)
        view = memoryview(data)
        while view:
            part = self.position//PART_SIZE
            if part >= PARTS:
                raise ValueError('frozen transport archive capacity exceeded')
            if part != self.part:
                if self.handle is not None:
                    self.handle.flush()
                    os.fsync(self.handle.fileno())
                    self.handle.close()
                self.handle = (self.output/f'part_{part:02}.bin').open('wb')
                self.part = part
            size = min(len(view), PART_SIZE-self.position % PART_SIZE)
            chunk = view[:size]
            self.handle.write(chunk)
            self.digest.update(chunk)
            self.position += size
            view = view[size:]
        return total

    def finish(self):
        if self.handle is not None:
            self.handle.flush()
            os.fsync(self.handle.fileno())
            self.handle.close()
            self.handle = None


def run(batch):
    sys.dont_write_bytecode = True
    assert 0 <= batch < 8
    output = Path.cwd()
    for part in range(PARTS):
        (output/f'part_{part:02}.bin').write_bytes(b'')
    receipt = {'schema': 'hepta-colab-frozen-batch-transport-v1', 'batch': batch,
               'scientific_request_id': f'neuron3fa20261201b{batch:02}',
               'execution_key': f'neuron3fa-confirmb-colab-b{batch:02}', 'input_sha256': INPUT_SHA}
    evidence = output/'evidence'
    try:
        manifest = {'schema': 'hepta-colab-immutable-input-parts-v1', 'archive_bytes': 2677399, 'archive_sha256': '8f08d17f9262fc5036a177cbb5c2b1a5b8fecc6970e7e08db79a4ec5e3c8d967', 'parts': [{'index': 0, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_00.bin', 'bytes': 65536, 'sha256': '9245562c4b6501b0b52c042b4162896e4977b593eebccee1d505a0f0a0096b9c'}, {'index': 1, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_01.bin', 'bytes': 65536, 'sha256': '43df0f76ce05b2b38cf4adaae3a403e77e75d8b7f5a758e57476290b6c1a1a40'}, {'index': 2, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_02.bin', 'bytes': 65536, 'sha256': 'cf038628a60cc820caaf8f9e92729db93e358b768ed065bfe11cf3d0be7e6181'}, {'index': 3, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_03.bin', 'bytes': 65536, 'sha256': 'c9656227f73357155eef5e0d45896db47c617f47c2c5428fdea6954c40c8c4f3'}, {'index': 4, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_04.bin', 'bytes': 65536, 'sha256': '702d54b0c114c87fa0cb41e5764d594dc078d149910e99f699079674a4906923'}, {'index': 5, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_05.bin', 'bytes': 65536, 'sha256': 'e17562f04a35e6e6c585299caa83ed9068a4c33f776c71889d62469d74b1ab09'}, {'index': 6, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_06.bin', 'bytes': 65536, 'sha256': 'ae75c906b81ad8fa28ee0ef25ce2ca6b0799a261fcbff99be47a34dcdaa5daa2'}, {'index': 7, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_07.bin', 'bytes': 65536, 'sha256': '9417b5c15e68accf50cdce9533e39e3dcacee36b90f7dd01d5e72d71ca0712ef'}, {'index': 8, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_08.bin', 'bytes': 65536, 'sha256': '5cfaf0a70f3cee6a36489554fa85d64414124996cfe8cfdd1feb2dd573234cc3'}, {'index': 9, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_09.bin', 'bytes': 65536, 'sha256': '3516746c5c8c20b5c72614115a8678955e98c03d97f87cc6eb1c8498a97b3c1b'}, {'index': 10, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_10.bin', 'bytes': 65536, 'sha256': 'd6afdd3fe80be715aca959f3f539e2ac33efc703f3d40c7ce07390ae59210770'}, {'index': 11, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_11.bin', 'bytes': 65536, 'sha256': '9451d5b97a6ec4c1bc0299123c34f2508e4228102bb531a75ff962026273e10a'}, {'index': 12, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_12.bin', 'bytes': 65536, 'sha256': 'af0c60b527fffc71528d830042006fbf44134a0b695c4d8888057e2657a0adfa'}, {'index': 13, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_13.bin', 'bytes': 65536, 'sha256': '6fffe2e6e3dc638b7cad9f8689cb477d8e73eaf9c0ca0aaf64ed8770e028bcc8'}, {'index': 14, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_14.bin', 'bytes': 65536, 'sha256': '55c8fcfb07c6dec13f54f379e2a8da6357e8883d357c8f059b1ee05ad1dfc77e'}, {'index': 15, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_15.bin', 'bytes': 65536, 'sha256': '2994c6488a738bf296e43aef87cb4f3b62a85d7863fc41b1f20df3e92dac1c49'}, {'index': 16, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_16.bin', 'bytes': 65536, 'sha256': 'e9ef479c545a6ba9d9b0023efcc86dd49abb4e7248b607b06a87a2c3b5163886'}, {'index': 17, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_17.bin', 'bytes': 65536, 'sha256': '01067a5f1e2c8570755b0e820b067b0129aff10fcd971493180d7d1868f0a059'}, {'index': 18, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_18.bin', 'bytes': 65536, 'sha256': '13ea1eb8151d3fdc11d39a018d205b1be23d9d8350d513f030bdd644171557cf'}, {'index': 19, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_19.bin', 'bytes': 65536, 'sha256': '63a41dc7f4ca5c84acf3bee0e5b3a1a3a3a436f489b969dd1b58079d66fed7ff'}, {'index': 20, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_20.bin', 'bytes': 65536, 'sha256': '5521d41a1a72867c749a0244b158219d758c8dd4b9de9a40b5e08c93d3283b55'}, {'index': 21, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_21.bin', 'bytes': 65536, 'sha256': '259fdc7752aa2b51d16a2cad8a18a0e2a66154d29b9fb2bd87335652b24dc384'}, {'index': 22, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_22.bin', 'bytes': 65536, 'sha256': 'aad157626fd867d0705b871b82070e5043e6c10d1bfeff5a2ee388d76bfbc74d'}, {'index': 23, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_23.bin', 'bytes': 65536, 'sha256': '33055f944492d84ad69f0aa89cb6f3de6c3e32c68869271cffcff7ede1554377'}, {'index': 24, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_24.bin', 'bytes': 65536, 'sha256': 'd84ef9490ad4668033148f6a09edfe1213af9527d4f15fb06d4d86468eb1976c'}, {'index': 25, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_25.bin', 'bytes': 65536, 'sha256': '9552f5b664b18330074c3096f8ff713c37c6354282ee9416378dac228d45ccf7'}, {'index': 26, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_26.bin', 'bytes': 65536, 'sha256': '5ca123569e169e12bbba32d582a001a6f5f87ad2c428042564e0b9b883c50bdc'}, {'index': 27, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_27.bin', 'bytes': 65536, 'sha256': '87c06bc3bcadf7e0a3f2fdbfff95dc4735f0af6b2156326487df4947b7458d53'}, {'index': 28, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_28.bin', 'bytes': 65536, 'sha256': '11a8ec7bd13da60e95f8d68e811bb653747db731d691a89260f0cf12d2121f99'}, {'index': 29, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_29.bin', 'bytes': 65536, 'sha256': 'c60fd99eb011c6e24097a5199acfa718ec49bff7344ed1ec636bc9a014fce720'}, {'index': 30, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_30.bin', 'bytes': 65536, 'sha256': '13d29706131398edd026e677b30f9ddcbbb75dedcaa72d6b41ec2050d514a211'}, {'index': 31, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_31.bin', 'bytes': 65536, 'sha256': '1d875c16309ee4522ae752205fcb9db660628b5fd4a387687ba4d88b31d19d34'}, {'index': 32, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_32.bin', 'bytes': 65536, 'sha256': '1ed697b943886ba3863de7c4bc2bdccf046640885a2f86812d93a482ad0cd8f1'}, {'index': 33, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_33.bin', 'bytes': 65536, 'sha256': '5d998ffbc53660d5c19201c8f1fdf65eaef9d501b6d77cdf1f152348f46a7c0b'}, {'index': 34, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_34.bin', 'bytes': 65536, 'sha256': 'bcb6b559235e73df8625c0c21822bcb35975ed3ae8442080b6c736fea4ed6bb1'}, {'index': 35, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_35.bin', 'bytes': 65536, 'sha256': '0b022af1802d2a082a993aaecc708cb7189eae26921c265b4d6dfd35fec36e6c'}, {'index': 36, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_36.bin', 'bytes': 65536, 'sha256': 'ebdc548c8aff5b62c3ff3df397f59d994949e4263487e284470d8703fc4b5629'}, {'index': 37, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_37.bin', 'bytes': 65536, 'sha256': '335f84fd4238125963ce7d2849d99347249dd62bddcbe8a230851b575f32b00f'}, {'index': 38, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_38.bin', 'bytes': 65536, 'sha256': '37c975d22412069ed2b18f19c3f41833cd87c2422aa48dc257beb8201b873b92'}, {'index': 39, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_39.bin', 'bytes': 65536, 'sha256': '5790fba53c362844a97d31af10f892e2f5a04ed83b7a358a69f0836a56692d8b'}, {'index': 40, 'remote_path': '/content/hepta_neuron3fa_cbparts_8f08d17f9262fc50_40.bin', 'bytes': 55959, 'sha256': '4932c549a904701755064f25b68b7b3e00d878cb3ed14d296eafea0c0c1023c6'}]}
        chunks = []
        for part in manifest['parts']:
            chunk = Path(part['remote_path']).read_bytes()
            assert len(chunk) == part['bytes'] and hashlib.sha256(chunk).hexdigest() == part['sha256']
            chunks.append(chunk)
        raw = b''.join(chunks)
        assert len(raw) == 2677399 and hashlib.sha256(raw).hexdigest() == INPUT_SHA
        with tempfile.TemporaryDirectory(prefix='hepta-neuron-frozen-') as temporary:
            root = Path(temporary)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                for info in archive.infolist():
                    name = Path(info.filename)
                    assert not name.is_absolute() and '..' not in name.parts
                    assert info.file_size < 32*1024*1024
                archive.extractall(root)
            sys.path.insert(0, str(root/'source/wsp_analytic_belief_cloud_confirm_20261201'))
            from run_batch import provider_main
            provider_main(root, batch, evidence, receipt['scientific_request_id'])
            receipt['scientific_success'] = not (evidence/'FAILURE.json').exists()
    except BaseException:
        evidence.mkdir(exist_ok=True)
        (evidence/'TRANSPORT_FAILURE.json').write_text(json.dumps({'error': traceback.format_exc()}, indent=2)+'\n')
        receipt['scientific_success'] = False
    finally:
        writer = SplitWriter(output)
        try:
            with zipfile.ZipFile(writer, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
                for path in sorted(evidence.rglob('*')):
                    if path.is_file():
                        archive.write(path, path.relative_to(evidence).as_posix())
        finally:
            writer.finish()
        receipt['archive_bytes'] = writer.position
        receipt['archive_sha256'] = writer.digest.hexdigest()
        receipt['parts'] = []
        for part in range(PARTS):
            path = output/f'part_{part:02}.bin'
            raw = path.read_bytes()
            receipt['parts'].append({'path': path.name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        (output/'BATCH_TRANSPORT.json').write_text(json.dumps(receipt, indent=2)+'\n')
        print(json.dumps(receipt), flush=True)


if __name__ == '__main__':
    run(BATCH_INDEX)
