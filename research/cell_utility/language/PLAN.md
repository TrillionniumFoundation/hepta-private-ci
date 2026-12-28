# From hand-written prompts to independently authored customer language

The proxy retail student covered known cues and failed on two handcrafted
stress conditions. Test just the intent front end on [Bitext customer
support](https://github.com/bitext/customer-support-llm-chatbot-training-dataset/tree/72ea2203180d14a416b579c657033ecd21e59a11),
[CDLA Sharing 1.0](https://github.com/bitext/customer-support-llm-chatbot-training-dataset/blob/72ea2203180d14a416b579c657033ecd21e59a11/LICENSE.txt).
Pin CSV Git object 404649b80bb5ec57463d7ce7e17bc48e63b01fbc before
reading its content. Public documentation, schema, example cancellation
requests from search and the label list are known. This is an exposed
public benchmark, not a confidential blind panel. Do not redistribute text,
rows, teachers' answers, model parameters or sample keys. Never infer
consent to a transaction from any utterance. Even an order cancellation
question is just a topic.

1. Use instructions only. Three directly matching topics in order are
   track_order, cancel_order and change_shipping_address. Pool all other
   labels as outside these topics. Refund requests are not the same as
   returning all items. The fourth output means outside or unsure. Keep
   score on confusions with track_refund, change_order and
   set_up_shipping_address. No simulated write, no domain completion claim.
2. Lowercase, remove variable slots and retain ASCII letters. Count each
   unique normalized utterance once. Exclude contradictory labels. Group
   templates by the sorted set of tokens after dropping function words
   fixed in the code. Assign two thirds to development by hash, one third
   to evaluation. Exclude from evaluation any instruction with word set
   Jaccard at least 0.8 against development. Report all counts. No exposure
   of evaluation instructions to feature fitting or sample selection.
3. Compare the original B cue detector with no training against fixed
   character hashing (64 dimensions) and training-only TF-IDF of word
   unigrams and bigrams plus character 3 to 5 grams compressed to 64
   dimensions by SVD. Learn the latter basis from all development
   instructions, charge this unlabeled pool separately. Each method uses
   the same labeled prefix of 4, 16, 64 then 256 examples per **pooled**
   label ordered by deterministic hash. Use only available development
   items. Ridge penalty 4 includes bias. Quantize Q24 and check candidate
   scores by native Rust. Treat ties as outside. No calibration or threshold
   adjustments after scoring. Freeze model digests before scoring.
4. Primary comparison at 64 examples per label is against original cues
   on four-label macro recall and the proportion of outside requests routed
   to one of the three topics. Require both higher macro recall **and**
   no more outside false positives. Include overall accuracy, precision per
   topic and the three confusing outside labels. Report all budgets,
   a constant outside baseline, and exact confusion tables. The four
   pooled classes are not balanced in the evaluation set.
