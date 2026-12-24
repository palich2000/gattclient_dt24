#!/usr/bin/env python3
"""Exercise the real shell wrapper with sandbox files and mocked system commands."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/try-scan-first.sh'
STUB = '''#!/usr/bin/python3
import json,os,sys,shutil
from pathlib import Path
p=Path(os.environ['STUB_STATE']);s=json.loads(p.read_text())
name=Path(sys.argv[0]).name;a=sys.argv[1:]
if name=='sudo':
 if a==['-v']:sys.exit(0)
 name,a=a[0],a[1:]
s['calls'].append([name]+a);p.write_text(json.dumps(s))
if name=='id':print('palich')
elif name=='hostname':print('zigbeegate')
elif name=='systemctl':
 if a[0]=='is-active':print('active')
 elif 'LoadState' in a:print('not-found')
 elif a[0]=='show':print('ActiveState=active')
elif name=='hciconfig':
 if 'reset' not in a:print('BD Address: 00:1A:7D:DA:71:09')
elif name=='hcitool':
 s['reads']+=1;p.write_text(json.dumps(s));print('Connections:')
 if s['scenario']=='stuck' or s['reads']<3:print('    > LE 70:BF:48:9E:1B:42 handle 71 state 1')
elif name=='install':shutil.copyfile(a[-2],a[-1]);os.chmod(a[-1],0o755)
elif name=='stat':print('0:0:755')
elif name=='date':print('2026-11-20T19:16:43+00:00' if '--iso-8601=seconds' in a else '2026-11-20 19:16:43')
elif name=='journalctl':
 if 'T' in a[a.index('--since')+1]:print('Failed to parse timestamp',file=sys.stderr);sys.exit(1)
 print('mock trial log')
'''

class WrapperTests(unittest.TestCase):
    def run_case(self, scenario, existing=False):
        with tempfile.TemporaryDirectory(prefix='scan-first-wrapper-') as tmp:
            root=Path(tmp);tools=root/'bin';tools.mkdir()
            base=root/'stage';base.mkdir();dst=root/'protected-binary'
            source=base/'gattclient-ruuvi-scan-first';source.write_text('#!/bin/sh\nexit 0\n');source.chmod(0o755)
            if existing:dst.write_bytes(source.read_bytes());dst.chmod(0o755)
            state=root/'state.json';state.write_text(json.dumps({'scenario':scenario,'reads':0,'calls':[]}))
            for name in ('sudo','id','hostname','systemctl','hciconfig','hcitool','install','stat','date','journalctl','sleep','systemd-run'):
                p=tools/name;p.write_text(STUB);p.chmod(0o755)
            script=SCRIPT.read_text().replace('base=/home/palich/hermes/ble-mqtt-deploy','base='+str(base)).replace('dst=/usr/local/libexec/ble-mqtt/gattclient-ruuvi-scan-first','dst='+str(dst))
            script=script.replace('hash=246d0d257eb4ba8c7d4f7848bff431cde088b64a2556b72fdf289991a0233304','hash='+hashlib.sha256(source.read_bytes()).hexdigest())
            p=root/'trial.sh';p.write_text(script)
            r=subprocess.run(['bash',str(p)],env=dict(os.environ,PATH=str(tools)+':'+os.environ['PATH'],STUB_STATE=str(state)),text=True,capture_output=True,timeout=10)
            calls=json.loads(state.read_text())['calls']
            resets=[c for c in calls if c==['hciconfig','hci0','reset']]
            starts=[c for c in calls if c==['systemctl','start','ble-mqtt.service']]
            if scenario=='stuck':
                self.assertNotEqual(r.returncode,0)
                self.assertFalse(resets)
                self.assertTrue(starts)
            else:
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
                self.assertEqual(len(resets),1)
                self.assertTrue(starts)
                self.assertTrue(any(c[0]=='systemd-run' for c in calls))
                self.assertIn('mock trial log',(base/'scan-first-live.log').read_text())
            self.assertNotIn('Failed to parse timestamp',r.stderr)
    def test_delayed_disconnect(self):self.run_case('delayed')
    def test_verified_existing_candidate_can_retry(self):self.run_case('delayed',existing=True)
    def test_persistent_connection_refuses_reset(self):self.run_case('stuck')

if __name__=='__main__':unittest.main()
