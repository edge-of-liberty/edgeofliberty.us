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
    def test_entrypoint_invokes_only_online_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=root/'_src'
            src.mkdir()
            for name in ('process_orders.sh','unattended.sh'):
                (src/name).write_bytes(Path(__file__).with_name(name).read_bytes())
            py=root/'.venv-sheets/bin/python'
            py.parent.mkdir(parents=True)
            py.write_text('#!/bin/bash\necho "$@"\n')
            py.chmod(0o700)
            for args in ([],['--dry-run']):
                output=subprocess.check_output(['bash',src/'process_orders.sh',*args],text=True)
                self.assertEqual(output.split(),['-B',str(src/'online_orders.py'),*args])

    def test_normal_run_processes_all_pending_once_without_prompts(self):
        from test_online_orders import fixture
        items=[]
        for c in 'ab':
            order,_=fixture()
            order.update(id=c*48,kind='page_change')
            items.append(dict(order=order,review=None))
        items.append(dict(order={'id':'c'*48},review={'state':'published'}))
        plan=dict(oldSlug='maker',slug='maker',businessName='Maker',updates=[],files=[])
        def applied(order,review,planning):
            next(i for i in items if i['order']==order)['review']={'state':'applied'}
        with patch.object(orders,'bridge',return_value=items),patch.object(orders,'Planning'), \
             patch('approved_orders.already_paid',return_value=False),patch.object(orders,'make_plan',return_value=plan), \
             patch.object(orders,'save',side_effect=lambda order,review:review) as save, \
             patch.object(orders,'apply_approval',side_effect=applied) as apply,patch('builtins.input') as prompt:
            orders.review_orders()
            orders.review_orders()
            for fn in (save,apply):
                self.assertEqual([c.args[0]['id'] for c in fn.call_args_list],['a'*48,'b'*48])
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

    def test_credentials_are_scoped_to_local_runs(self):
        script=Path(__file__).with_name('unattended.sh').resolve()
        for runner in ('true','false'):
            env=dict(PATH='/usr/bin:/bin',HOME='/tmp/example',GITHUB_ACTIONS=runner,
                     AWS_PROFILE='default',AWS_DEFAULT_PROFILE='other',AWS_SESSION_TOKEN='fixture',
                     AWS_ACCESS_KEY_ID='fixture',AWS_SECRET_ACCESS_KEY='fixture')
            check = ('test "$AWS_SESSION_TOKEN" = fixture && test "$AWS_PROFILE" = default'
                     if runner=='true' else
                     'test "$AWS_PROFILE" = eol-local-publisher && test "$AWS_REGION" = us-east-2 && '
                     'test "$AWS_SHARED_CREDENTIALS_FILE" = "$HOME/.aws/credentials" && '
                     'test -z "${AWS_DEFAULT_PROFILE-}${AWS_SESSION_TOKEN-}${AWS_ACCESS_KEY_ID-}${AWS_SECRET_ACCESS_KEY-}"')
            subprocess.run(['/bin/bash','-euc','ROOT=$PWD; source "$1"; '+check,'bash',str(script)],env=env,check=True)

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
