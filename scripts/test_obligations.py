import datetime as dt
import unittest
import obligations as ob


class DeadlineTests(unittest.TestCase):
    def test_example(self):
        today = dt.date(2030, 1, 3)
        rows = ob.collect(ob.ROOT / 'examples', today)
        report = ob.group(rows, today, 30)
        self.assertEqual(len(rows), 2)
        self.assertFalse(report['problems'])
        self.assertEqual(report['due_soon'][0]['due'], dt.date(2030, 1, 15))
        self.assertEqual(report['later'][0]['kind'], 'document')

    def test_notice(self):
        self.assertEqual(ob.compute('2030-12-31 less 3m'), dt.date(2030, 9, 30))

    def test_annual_requires_confirmation(self):
        with self.assertRaises(ValueError):
            ob.compute('yearly 12-31')
        self.assertEqual(ob.compute('yearly 12-31', '2029-12-31'), dt.date(2030, 12, 31))

    def test_invalid_expiry(self):
        self.assertTrue(ob.read_reference('test.md', '---\nvalid-until: 2030-02-31\n---')['problem'])


if __name__ == '__main__':
    unittest.main()
