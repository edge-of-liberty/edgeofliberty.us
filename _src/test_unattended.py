import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import online_orders as orders
import site_build as build
from run_summary import count,take_counts

class RemoteTests(unittest.TestCase):
    def test_no_implicit_or_partial_approval(self):
        items=[dict(order={'id':c*48},review=None) for c in 'ab']
        with patch.object(orders,'bridge',return_value=items),patch.object(orders,'Planning') as planning,patch('builtins.input') as prompt:
            for ids in [[],['a'*48]]:
                with self.assertRaises(SystemExit) as result:orders.review_orders(approved_ids=ids)
                self.assertEqual(result.exception.code,75)
            with self.assertRaises(RuntimeError):orders.review_orders(approved_ids=['*'])
            planning.assert_not_called()
            prompt.assert_not_called()

    def test_retry_saved_approval_without_new_permission(self):
        from test_online_orders import fixture
        items=[dict(order=fixture()[0],review={'state':'approved'})]
        with patch.object(orders,'bridge',return_value=items),patch.object(orders,'Planning'),patch.object(orders,'apply_approval') as apply,patch.object(orders,'save') as save:
            orders.review_orders()
            apply.assert_called_once()
            save.assert_not_called()

    def test_shell_is_noninteractive(self):
        script=Path(__file__).with_name('unattended.sh').resolve()
        subprocess.run(['/bin/bash','-ec','ROOT=$PWD; source "$1"; ! read answer; test "$GIT_TERMINAL_PROMPT" = 0; test "$GH_PROMPT_DISABLED" = 1; [[ "$GIT_SSH_COMMAND" == *BatchMode=yes* ]]','bash',str(script)],env={'PATH':'/usr/bin:/bin'},input=b'no\n',check=True)

    def test_counts_are_consumed_once(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,EOL_COUNTS=tmp+'/counts'):
            count('mail',2);count('online',1)
            self.assertEqual(take_counts(),'2 imported, 1 approvals applied')
            self.assertEqual(take_counts(),'checked')

    def test_phone_report_and_exit(self):
        for code,label in [(75,'PENDING'),(1,'FAILED'),(0,'SUCCESS')]:
            out=io.StringIO()
            with patch('sys.argv',['build','all']),patch.object(build,'check_destination'),patch.object(build,'deploy_backend',side_effect=subprocess.CalledProcessError(code,'deploy') if code else None),patch.object(build,'process_online_orders'),patch.object(build,'build_eol',return_value=None),patch.object(build,'build_standalone'),patch.object(build,'publish') as publish,patch.object(build,'verify_pages'),patch.object(build,'booking_repo',return_value=Path('.')),patch.object(build,'git'),patch.object(build,'run',return_value=subprocess.CompletedProcess([],0,'{"vendors":1,"version":"abcd"}')),patch.object(build,'run_online_orders'),patch.object(build,'sync_sitemap_sheet'),contextlib.redirect_stdout(out):
                if code:
                    with self.assertRaises(SystemExit) as result:build.cli()
                    self.assertNotEqual(result.exception.code,0)
                    publish.assert_not_called()
                else:
                    build.cli()
                    self.assertIn('eligible receipts verified',out.getvalue())
                self.assertIn('Overall '+label,out.getvalue())
