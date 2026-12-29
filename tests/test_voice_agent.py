import unittest

from voice_agent import (Catalog, State, VoiceOrderingAgent,
                         generate_catalog, parse_order_utterance)


class TestCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(generate_catalog(5000))

    def test_catalog_scale_and_unique_skus(self):
        self.assertEqual(len(self.catalog.products), 5000)
        self.assertEqual(len({p.sku for p in self.catalog.products}), 5000)

    def test_search_finds_product(self):
        hits = self.catalog.search("cola classic 500ml")
        self.assertTrue(hits)
        self.assertIn("Cola", hits[0].name)

    def test_prefix_search_for_noisy_transcripts(self):
        hits = self.catalog.search("chocol")
        self.assertTrue(any("Chocolate" in p.name for p in hits))


class TestParsing(unittest.TestCase):
    def test_digit_quantity(self):
        p = parse_order_utterance("order 20 cases of cola classic 500ml please")
        self.assertEqual(p.quantity, 20)
        self.assertIn("cola", p.product_query)

    def test_number_word_quantity(self):
        p = parse_order_utterance("add fifty toned milk")
        self.assertEqual(p.quantity, 50)

    def test_no_quantity(self):
        self.assertIsNone(parse_order_utterance("I need potato chips").quantity)


class TestDialogue(unittest.TestCase):
    def setUp(self):
        self.agent = VoiceOrderingAgent(Catalog(generate_catalog(5000)))

    def test_full_order_flow(self):
        r = self.agent.handle("Order 20 cases of cola classic 500ml please")
        self.assertIn("Added 20", r.text)
        r = self.agent.handle("place order")
        self.assertEqual(r.state, State.AWAITING_CONFIRMATION)
        r = self.agent.handle("yes")
        self.assertEqual(r.state, State.DONE)
        self.assertIsNotNone(r.order)
        self.assertEqual(r.order.lines[0].quantity, 20)
        self.assertGreater(r.order.total, 0)

    def test_quantity_prompt_flow(self):
        r = self.agent.handle("I need potato chips classic 200g")
        self.assertEqual(r.state, State.AWAITING_QUANTITY)
        r = self.agent.handle("ten")
        self.assertIn("Added 10", r.text)

    def test_cancel_flow(self):
        self.agent.handle("Order 5 cola classic 500ml")
        self.agent.handle("place order")
        r = self.agent.handle("no")
        self.assertIn("cancelled", r.text)
        self.assertEqual(self.agent.cart, [])

    def test_unknown_product(self):
        r = self.agent.handle("order 3 flux capacitors")
        self.assertIn("couldn't find", r.text)


if __name__ == "__main__":
    unittest.main()
