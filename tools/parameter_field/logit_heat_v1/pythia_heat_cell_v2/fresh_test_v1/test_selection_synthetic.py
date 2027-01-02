"""Only synthetic strings/tokens: no public corpus, tokenizer or model load."""
import hashlib
import unittest
import numpy as np
from select_panel import SelectionFailure,select_panel,token_hash


class SelectionTests(unittest.TestCase):
    def test_full_old_exclusions_and_no_redraw(self):
        old_article,old_prefix,new1,duplicate,new2 = 'old article','old prefix','new one','duplicate','new two'
        rows = {old_prefix:np.arange(129),new1:np.arange(129)+300,duplicate:np.arange(129)+300,
                new2:np.arange(129)+600}
        exclusions = {'article_sha256':[hashlib.sha256(old_article.encode()).hexdigest()],
                      'prefix64_sha256':[token_hash(rows[old_prefix][:64])],
                      'prefix128_sha256':[],'tokens129_sha256':[]}
        selected,receipt = select_panel([old_article,old_prefix,new1,duplicate,new2],lambda text:rows[text],exclusions,count=2)
        self.assertEqual([row['article_index'] for row in selected],[2,4])
        self.assertEqual([row['outcome'] for row in receipt['trace']],['old_article_excluded',
            'old_token_identity_excluded','selected','selected_prefix_duplicate_excluded','selected'])
        with self.assertRaises(SelectionFailure) as failure:
            select_panel([old_article,old_prefix,new1],lambda text:rows[text],exclusions,count=2)
        self.assertEqual(failure.exception.receipt['selected_articles'],1)
        self.assertEqual(failure.exception.receipt['status'],'failed_insufficient_unexposed_articles')


if __name__=='__main__':
    unittest.main()
