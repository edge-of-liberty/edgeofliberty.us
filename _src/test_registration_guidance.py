"""Public registration guidance stays linked and does not change form contracts."""
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
class GuidanceTests(unittest.TestCase):
    def test_welcome_and_private_account_email_guidance(self):
        page=(ROOT/'booktest/index.html').read_text()
        for text in ['Welcome to The Edge of Liberty!', "Let's get you started!", 'Your Email Address', 'Your account email is private.', 'Public Email Address', 'href="/craft-fairs/#account-email"', 'id="email-form"', 'name="email"', 'id="notice"']:
            self.assertIn(text,page)
    def test_faq_has_email_anchor_and_no_obsolete_store_instructions(self):
        page=(ROOT/'craft-fairs/index.html').read_text()
        for text in ['id="account-email"','id="2027-pricing"','until we confirm','craft-fairs@edgeofliberty.us','America/Chicago','/booktest/']:
            self.assertIn(text,page)
        for text in ['/ols/products/','$20 per-event','2026 is shaping']:
            self.assertNotIn(text,page)
if __name__=='__main__':unittest.main()
