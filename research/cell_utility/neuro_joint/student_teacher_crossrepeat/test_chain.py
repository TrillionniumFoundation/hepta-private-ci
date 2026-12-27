"""Exercise the offline contracts, including a test upstream metric discrepancy."""
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256
import json

from . import chain


class Contracts(TestCase):
    def test_linked(self):
        report = chain.run()
        self.assertEqual(report["bindings"],53)
        self.assertEqual(report["subsets"],96)

    def test_changed_model(self):
        source = chain.read
        def changed(folder,key):
            data = source(folder,key)
            if (folder,key)==("longest","models.json"):
                data+=b"\n"
            return data
        with patch.object(chain,"read",side_effect=changed):
            with self.assertRaises(ValueError):
                chain.run()

    def test_changed_anchor_even_with_its_new_local_digest(self):
        source = chain.read
        report = json.loads(source("few","results.json"))
        data = report["results"]["service_lookup"]["studies"]["claude"]["all"]
        data["metrics"]["ART/three/pure"][0]+=1
        raw = json.dumps(report).encode()
        audit = json.loads(source("few","audit.json"))
        audit["source"] = sha256(raw).hexdigest()
        def changed(folder,key):
            if (folder,key)==("few","results.json"):
                return raw
            if (folder,key)==("few","audit.json"):
                return json.dumps(audit).encode()
            return source(folder,key)
        with patch.object(chain,"read",side_effect=changed):
            with self.assertRaises(ValueError):
                chain.run()
