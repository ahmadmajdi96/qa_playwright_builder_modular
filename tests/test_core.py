import os
import unittest

from app.core.jobs import safe_job_id


class CoreTests(unittest.TestCase):
    def test_safe_job_id_valid(self):
        self.assertEqual(safe_job_id("manual-7"), "manual-7")
        self.assertEqual(safe_job_id("job_1"), "job_1")

    def test_safe_job_id_invalid(self):
        with self.assertRaises(ValueError):
            safe_job_id("")
        with self.assertRaises(ValueError):
            safe_job_id("../bad")
        with self.assertRaises(ValueError):
            safe_job_id("bad/evil")


if __name__ == '__main__':
    unittest.main()
