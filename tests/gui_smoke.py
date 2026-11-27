"""Native selection/layout/summary and auth-cancellation smoke; no updates."""
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ubuntu_update.app import Utility, ICON, build_commands
from gi.repository import GLib, Gtk

class RejectedAuthentication:
    calls=[]
    def __init__(self,command,*args,**kwargs):
        self.calls.append(command)
        self.stdout=io.StringIO('');self.stdin=io.StringIO()
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def wait(self):return 126

class FailedAptRefresh:
    calls=[]
    def __init__(self,command,*args,**kwargs):
        self.calls.append(command)
        event={'type':'result','category':'Indici APT','status':'errore','detail':'Rete non disponibile'}
        self.stdout=io.StringIO(json.dumps(event)+'\n')
        self.stdin=io.StringIO()
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def wait(self):return 1

app=Utility(autostart=False)
patcher=patch('ubuntu_update.app.subprocess.Popen',RejectedAuthentication)
refresh_patcher=patch('ubuntu_update.app.subprocess.Popen',FailedAptRefresh)

def finished():
    if app.running:return True
    assert app.check.get_sensitive()
    assert 'Autenticazione annullata' in app.status.get_text()
    assert app.last_summary is not None
    patcher.stop()
    app.last_summary.response('close')
    print('Native split layout, app icon, checkboxes, selective commands, final summary and cancelled auth: passed',flush=True)
    app.quit();return False

def refresh_failed():
    if app.running:return True
    assert FailedAptRefresh.calls==[build_commands(Path('/sample'),'refresh-scan',[])[0]]
    assert 'scansione non eseguita' in app.status.get_text()
    assert app.last_summary is None
    refresh_patcher.stop()
    RejectedAuthentication.calls.clear()
    patcher.start();app.start(action='refresh-scan')
    GLib.timeout_add(100,refresh_cancelled)
    return False

def refresh_cancelled():
    if app.running:return True
    assert RejectedAuthentication.calls==[build_commands(Path('/sample'),'refresh-scan',[])[0]]
    assert app.status.get_text()=='Autenticazione annullata; scansione non eseguita.'
    assert app.last_summary is None
    patcher.stop()
    RejectedAuthentication.calls.clear()
    patcher.start();app.start(action='system')
    GLib.timeout_add(100,finished)
    return False

def verify():
    assert app.win.get_visible()
    assert app.panes.get_orientation()==Gtk.Orientation.HORIZONTAL
    assert Gtk.IconTheme.get_for_display(app.win.get_display()).has_icon(ICON)
    assert not app.run.get_sensitive()
    scan=build_commands(Path('/sample'),'scan',[])
    assert scan==[['/usr/bin/python3','/sample/engine.py'],['/usr/bin/python3','/sample/user_worker.py']]
    refresh=build_commands(Path('/sample'),'refresh-scan',[])
    assert refresh==[
        ['/usr/bin/pkexec','/usr/lib/ubuntu-update-utility/helper','--refresh'],
        ['/usr/bin/python3','/sample/engine.py'],
        ['/usr/bin/python3','/sample/user_worker.py'],
    ]
    with patch.object(app,'start') as start:
        app.check.emit('clicked')
        start.assert_called_once_with(action='refresh-scan')
    for identifier,name in [('archive:Forge','Forge'),('snap:demo-app','demo-app')]:
        app.event(dict(type='candidate',id=identifier,name=name,current='1',available='2',kind='Snap' if identifier.startswith('snap:') else 'Standalone'),None)
    assert not app.rows,'Rows must appear only when discovery has finished'
    app.finished()
    assert len(app.rows)==2 and not app.run.get_sensitive()
    app.rows['archive:Forge'].set_active(True)
    assert app.run.get_sensitive() and app.selected_ids()==['archive:Forge']
    assert app.all_check.get_inconsistent()
    commands=build_commands(Path('/sample'),'selected',app.selected_ids())
    assert len(commands)==1 and 'user_worker.py' in commands[0][1]
    app.all_check.set_active(True)
    assert len(app.selected_ids())==2
    assert not app.all_check.get_inconsistent()
    app.action='selected';app.outcomes=[]
    app.event(dict(type='result',category='Forge',status='aggiornato',detail='2'),None)
    app.event(dict(type='completed',id='archive:Forge'),None)
    app.event(dict(type='result',category='Snap: demo-app',status='errore',detail='Test errore'),None)
    app.event(dict(type='summary',reboot=False),None)
    assert app.last_summary is None,'No modal before all phases finish'
    app.finished()
    dialog=app.last_summary
    view=dialog.get_extra_child().get_child();buf=view.get_buffer()
    text=buf.get_text(buf.get_start_iter(),buf.get_end_iter(),False)
    assert 'Aggiornati / eseguiti' in text and 'Falliti' in text and 'Test errore' in text
    assert 'archive:Forge' not in app.rows and 'snap:demo-app' in app.rows
    dialog.response('close')
    FailedAptRefresh.calls.clear()
    refresh_patcher.start();app.start(action='refresh-scan')
    GLib.timeout_add(100,refresh_failed)
    return False

GLib.timeout_add(1000,verify)
app.run([])
