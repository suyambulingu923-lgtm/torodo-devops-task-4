import unittest
from main import decide

LIMITS = (100, 1.4, 1)


class RuleTests(unittest.TestCase):
    def test_clear_failure_at_minimum(self):
        self.assertEqual(decide(500, 0, 100, 12, LIMITS), "stop")

    def test_too_few_requests(self):
        self.assertEqual(decide(500, 0, 99, 12, LIMITS), "go on")

    def test_similar_rates(self):
        self.assertEqual(decide(500, 20, 100, 4, LIMITS), "go on")


if __name__ == "__main__":
    unittest.main()
