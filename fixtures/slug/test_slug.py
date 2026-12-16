import unittest
from slug import slugify

class SlugTest(unittest.TestCase):
    def test_title(self):
        self.assertEqual(slugify("Red Fox"), "red-fox")
