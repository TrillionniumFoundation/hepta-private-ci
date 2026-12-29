import concurrent.futures
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from .store import consume,path,publish,read
from .worker import pack


class RestartTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.content = dict(index=0,source='x',history=np.ones((2,8,3)),
                            row=np.array([[0.,.2,.1],[.1,.1,.1]]),offset=np.array([.2,.1]),
                            selected=np.array([True,False]),active=np.ones(2,bool),
                            parent_read=np.array([.1,.6]))
        self.pin = publish(self.root,'version',0,self.content)

    def test_take_once(self):
        p = consume(self.root,0,self.pin,'x')
        use = read(self.root,'use',0,p,'x')
        np.testing.assert_allclose(use['chosen'],[.5,.6])
        with self.assertRaises(FileExistsError):
            consume(self.root,0,self.pin,'x')
        np.testing.assert_array_equal(read(self.root,'use',0,p,'x')['scores'],use['scores'])

    def test_identity(self):
        for pin,src in [('0000','x'),(self.pin,'other')]:
            with self.assertRaises(ValueError):
                consume(self.root,0,pin,src)
        self.assertFalse(path(self.root,'use',0).exists())
        file = path(self.root,'version',0)
        file.write_bytes(file.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            consume(self.root,0,self.pin,'x')

    def test_interruption(self):
        with patch('os.link',side_effect=OSError('simulated interruption before link')):
            with self.assertRaises(OSError):
                consume(self.root,0,self.pin,'x')
        self.assertEqual(len(list(self.root.iterdir())),1)
        consume(self.root,0,self.pin,'x')

    def test_stale(self):
        publish(self.root,'version',1,dict(self.content,index=1))
        with self.assertRaisesRegex(ValueError,'stale'):
            consume(self.root,0,self.pin,'x')

    def test_race(self):
        def duplicate(_):
            try:
                consume(self.root,0,self.pin,'x')
                return 1
            except FileExistsError:
                return 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(duplicate,range(8))),1)

    def test_no_objects(self):
        with self.assertRaises(TypeError):
            publish(self.root,'use',0,{'unsafe':object()})

    def test_invalid_stream(self):
        for block in ([],[[True]],[[0,1,2]],[[0]*9]):
            with self.assertRaises(ValueError):
                pack(block,8)
        a,b = pack([[1,0],[0]],2)
        self.assertEqual(a.tolist(),[[1,0],[0,-1]])
        self.assertEqual(b[1,1,1],0.)
        self.assertEqual(b[1,1,5],0.)

    def test_same_version(self):
        with self.assertRaises(FileExistsError):
            publish(self.root,'version',0,self.content)
        read(self.root,'version',0,self.pin,'x')
