import unittest
from ubuntu_update.engine import protected_change
class Safety(unittest.TestCase):
    def test_protected(self):
        for text in ['Remv linux-image-1', 'Purg app']:
            self.assertTrue(protected_change(text))
    def test_regular(self):
        self.assertFalse(protected_change('Inst curl (1)'))
        self.assertFalse(protected_change('Inst forticlient (1)'))

from ubuntu_update import engine
from tests_support import FakeSession

class UpdateChecks(unittest.TestCase):
    def test_apt_refresh_runs_only_index_update(self):
        session=FakeSession()
        engine.apt_refresh(session)
        self.assertEqual(session.commands,[['/usr/bin/apt-get','-o','DPkg::Lock::Timeout=60','-o','APT::Update::Error-Mode=any','update']])

    def test_refresh_mode_requires_root(self):
        with patch('sys.argv',['engine.py','--refresh']),patch('ubuntu_update.engine.os.geteuid',return_value=1000):
            self.assertEqual(engine.main(),1)

    def test_apt_check_reports_packages_and_local_index_limit(self):
        session=FakeSession()
        output='Listing...\ndocker-desktop/noble 4.40.0 amd64 [upgradable from: 4.39.0]\n'
        with patch('ubuntu_update.engine.capture',return_value=output):
            engine.apt_check(session)
        self.assertEqual(session.results[-1]['status'],'aggiornamento disponibile')
        self.assertIn('docker-desktop',session.results[-1]['detail'])
        self.assertIn('indici APT locali',session.results[-1]['detail'])

    def test_apt_check_reports_no_updates_in_local_index(self):
        session=FakeSession()
        with patch('ubuntu_update.engine.capture',return_value='Listing...\n'):
            engine.apt_check(session)
        self.assertEqual(session.results[-1]['status'],'nessun aggiornamento')

    def test_snap_check_reports_available_updates(self):
        session=FakeSession()
        with patch('ubuntu_update.engine.capture',side_effect=[
            'Name Version Rev Size Publisher Notes\nhello-world 2.0 10 1MB vendor -\n',
            'Name Version Rev Tracking Publisher Notes\nhello-world 1.0 9 latest/stable vendor -\n',
        ]):
            engine.snap_update(session,False)
        self.assertEqual(session.results[-1]['status'],'aggiornamento disponibile')
        self.assertIn('hello-world',session.results[-1]['detail'])

    def test_snap_check_reports_no_updates(self):
        session=FakeSession()
        with patch('ubuntu_update.engine.capture',side_effect=[
            'Name Version Rev Size Publisher Notes\n',
            'Name Version Rev Tracking Publisher Notes\n',
        ]):
            engine.snap_update(session,False)
        self.assertEqual(session.results[-1]['status'],'nessun aggiornamento')

from ubuntu_update.engine import cleanup_plan
from ubuntu_update.runtime import Session, Cancelled
from unittest.mock import patch
import io

class Cleanup(unittest.TestCase):
    def test_kernel_and_utility_never_removed(self):
        for package in ('linux-image-6.17.0', 'linux-modules-6.17.0', 'ubuntu-update-utility'):
            self.assertTrue(cleanup_plan('Remv '+package)[1])
    def test_normal_cleanup_requires_candidates(self):
        self.assertEqual(cleanup_plan('Remv libunused (1.0)'), (['libunused'], False))
    def test_no_candidates(self):
        self.assertEqual(cleanup_plan('0 to remove'), ([],False))

class Protocol(unittest.TestCase):
    def test_only_explicit_confirmation(self):
        for response in ('{}\n','yes\n','{"approve": "true"}\n'):
            with patch('sys.stdin',io.StringIO(response)):
                self.assertFalse(Session(io.StringIO()).confirm('title','body'))
    def test_closed_pipe_cancels(self):
        with patch('sys.stdin',io.StringIO('')):
            with self.assertRaises(Cancelled): Session(io.StringIO()).confirm('title','body')
    def test_checkpoint_cancel(self):
        with patch('sys.stdin',io.StringIO('{"cancel": true}\n')):
            with self.assertRaises(Cancelled): Session(io.StringIO()).checkpoint()

class KernelRetention(unittest.TestCase):
    def test_running_and_reserve_protected(self):
        keep={'6.17.0-1-generic','6.17.0-2-generic'}
        for package in ('linux-image-6.17.0-1-generic','linux-modules-6.17.0-2-generic','linux-headers-6.17.0-1'):
            self.assertTrue(cleanup_plan('Remv '+package,keep)[1])
    def test_older_kernel_can_be_removed(self):
        self.assertFalse(cleanup_plan('Remv linux-image-6.17.0-1-generic',{'6.17.0-2-generic','6.17.0-3-generic'})[1])
    def test_kernel_metapackage_protected(self):
        self.assertTrue(cleanup_plan('Remv linux-image-generic',{'6.17.0-2-generic'})[1])


class CleanupHook(unittest.TestCase):
    def test_multiarch_and_residual_config(self):
        from ubuntu_update.apt_cleanup_hook import removals
        plan = io.StringIO(
            "VERSION 3\nAPT::Architecture=amd64\n\n"
            "libfixture 1.0 amd64 same > - - none **REMOVE**\n"
            "libfixture 1.0 i386 same > - - none **REMOVE**\n"
            "residual 2.0 all none > - - none **REMOVE**\n"
        )
        self.assertEqual(removals(plan), [
            ('libfixture','amd64','1.0'), ('libfixture','i386','1.0'), ('residual','all','2.0'),
        ])

    def test_rejects_wrong_version_and_other_actions(self):
        from ubuntu_update.apt_cleanup_hook import removals
        for plan in (
            "VERSION 2\n\n",
            "VERSION 3\n\nfixture 1.0 all none = 1.0 all none **CONFIGURE**\n",
        ):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                removals(io.StringIO(plan))
