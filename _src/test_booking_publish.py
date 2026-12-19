"""Publication wiring tests: all network, Git, and AWS writes are mocked."""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import site_build as build

class BookingPublicationTests(unittest.TestCase):
 def run_main(self,command,fail_booking=False):
  calls=[]
  def publish(repo,target):calls.append(target)
  def booking(source):
   calls.append('booking')
   if fail_booking:raise RuntimeError('denied')
  with patch('sys.argv',['build',command]),patch.object(build,'check_destination'),patch.object(build,'deploy_backend',side_effect=lambda:calls.append('code')),patch.object(build,'verify_pages',side_effect=lambda repo,target:calls.append('verified '+target)),patch.object(build,'process_online_orders'),patch.object(build,'build_eol'),patch.object(build,'build_standalone'),patch.object(build,'publish',side_effect=publish),patch.object(build,'publish_booking_snapshot',side_effect=booking),patch.object(build,'sync_sitemap_sheet',side_effect=lambda:calls.append('sitemap')),contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
   build.main()
  return calls
 def test_approval_failure_blocks_build_and_push(self):
  with patch('sys.argv',['build','eol']),patch.object(build,'deploy_backend'),patch.object(build,'process_online_orders',side_effect=RuntimeError('approval not persisted')),patch.object(build,'build_eol') as generate,patch.object(build,'publish') as publish:
   with self.assertRaisesRegex(RuntimeError,'approval not persisted'):build.main()
   generate.assert_not_called();publish.assert_not_called()
 def test_normal_all_includes_snapshot_after_website_push(self):
  self.assertEqual(self.run_main('all'),['code','eol','chh','verified eol','verified chh','booking','sitemap'])
 def test_snapshot_failure_is_visible_even_if_website_push_succeeded(self):
  with self.assertRaisesRegex(SystemExit,'booking snapshot'):self.run_main('all',True)
 def test_build_only_never_publishes_snapshot(self):
  self.assertEqual(self.run_main('build-only'),[])
 def test_private_sources_never_enter_website_staging(self):
  for path in ['_local/google-sheets/build-fixture/booking-planning-2027.csv','_local/eol-vendors.json','private/eol-vendors.json']:
   self.assertFalse(build.eol_allowed(path,set()))
 def test_export_uses_exact_build_snapshot_after_vendor_pages_exist(self):
  calls=[]
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);source=root/'website-planning.json';source.write_text('{}')
   with patch.object(build,'source_digest'),patch.object(build,'ROOT',root),patch.object(build,'planning_snapshot',return_value=contextlib.nullcontext((source,'dual'))),patch.object(build,'build_legacy_links'),patch.object(build,'build_component',side_effect=lambda name,*a:calls.append(name)),patch.object(build,'prepare_booking_snapshot',side_effect=lambda csv:calls.append(csv.name)),patch.object(build,'tracked',return_value=set()),patch.object(build,'write_sitemap'),patch.object(build,'run_online_orders'):
    build.build_eol('2026-11-28')
   self.assertEqual(calls[-1],'booking-planning-2027.csv');self.assertLess(calls.index('vendors'),len(calls)-1)

 def test_all_order_steps_use_native_sheets_interpreter(self):
  python=str(build.ROOT/'.venv-sheets/bin/python')
  with patch.object(build.sys,'platform','darwin'),patch.object(Path,'is_file',return_value=True),patch.object(build.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'1')),patch.object(build,'run') as call:
   for args in [(),('--stage-publication',),('--publication-requested','a'*64)]:
    build.run_online_orders(*args)
    call.assert_called_with('/usr/bin/arch','-arm64',python,'-B',build.SRC/'online_orders.py',*args)
   with patch.object(build.sys,'platform','linux'):
    self.assertEqual(build.sheets_python(),[python])
 def test_snapshot_success_survives_history_failure(self):
  version='b'*64
  with patch.object(build,'booking_repo'),patch.object(build,'git',return_value='commit'),patch.object(build,'run',return_value=subprocess.CompletedProcess([],0,'{"vendors":1,"version":"'+version+'"}')) as publish,patch.object(build,'run_online_orders',side_effect=subprocess.CalledProcessError(1,'history')) as follow:
   with self.assertRaisesRegex(build.PublicationError,'Snapshot verified'):build.publish_booking_snapshot()
   publish.assert_called_once()
   follow.assert_called_once_with('--publication-requested',version)

class DeploymentGates(unittest.TestCase):
 def test_failed_deploy_stops_before_websites(self):
  with patch('sys.argv',['build','all']),patch.object(build,'check_destination'),patch.object(build,'deploy_backend',side_effect=RuntimeError('wrong revision')),patch.object(build,'build_eol') as generate,patch.object(build,'publish') as push:
   with self.assertRaisesRegex(RuntimeError,'wrong revision'):build.main()
   generate.assert_not_called();push.assert_not_called()

 def test_publication_error_prevents_snapshot_and_emails(self):
  with patch('sys.argv',['build','eol']),patch.object(build,'deploy_backend'),patch.object(build,'process_online_orders'),patch.object(build,'build_eol'),patch.object(build,'publish'),patch.object(build,'verify_pages',side_effect=RuntimeError('failed')),patch.object(build,'publish_booking_snapshot') as publish:
   with self.assertRaisesRegex(SystemExit,'eol'):build.main()
   publish.assert_not_called()

 def test_pages_wait_for_exact_commit_and_stop_on_error(self):
  with patch.object(build,'git',return_value='expected'),patch.object(build.time,'sleep') as wait,patch.object(build,'pages_status',side_effect=['pending','built','errored']) as status:
   build.verify_pages(build.ROOT,'eol')
   status.assert_called_with('edgeofliberty.us','expected')
   wait.assert_called_once()
   with self.assertRaisesRegex(RuntimeError,'errored'):build.verify_pages(build.ROOT,'chh')

 def test_changed_sheets_do_not_publish_a_stale_snapshot(self):
  with patch.object(build,'planning_snapshot',return_value=contextlib.nullcontext(('sheet','dual'))),patch.object(build,'source_digest',return_value='new'),patch.object(build,'run') as publish:
   with self.assertRaisesRegex(RuntimeError,'changed'):build.publish_booking_snapshot('old')
   publish.assert_not_called()
