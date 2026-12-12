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
        for text in ['id="account-email"','{% include vendor-season-2027.html %}','until we confirm','craft-fairs@edgeofliberty.us','/book/']:
            self.assertIn(text,page)
        for text in ['/booktest/','/ols/products/','$20 per-event','2026 is shaping']:
            self.assertNotIn(text,page)
    def test_shared_vendor_terms_and_event_links(self):
        import json, re
        terms=(ROOT/'_includes/vendor-season-2027.html').read_text()
        for text in ['America/Chicago','12 feet by 12 feet','$25','$40','$50','$200 through December 31, 2026','$250 from January 1, 2027','April 1, 2027','nonrefundable']:
            self.assertIn(text,terms)
        self.assertIn('{% include vendor-season-2027.html %}',(ROOT/'book/index.html').read_text())
        graph=json.loads((ROOT/'_includes/events_schema.json').read_text().split('>',1)[1].split('</script>')[0])
        dates=[e['url'].split('/')[-2] for e in graph['@graph'] if e.get('startDate','').startswith('2027-')]
        self.assertEqual(len(set(dates)),13)
        self.assertEqual(re.findall(r'href="/([^/]+-2027)/"',terms),dates)
if __name__=='__main__':unittest.main()
