#!/usr/bin/env python3
"""Scan-first is an explicit bounded experiment; no hardware touched here."""
import subprocess
import sys
binary = sys.argv[1]
cmd = [binary, '-D', '-d', '70:BF:48:9E:1B:42', '--ruuvi', 'DE:4D:F8:3F:DA:91', '--scan-first', '--check-config']
r = subprocess.run(cmd, capture_output=True, text=True)
assert r.returncode == 0, r.stdout+r.stderr
r = subprocess.run([binary, '-D', '--scan-first', '--check-config'], capture_output=True, text=True)
assert r.returncode != 0, 'scan-first without Ruuvi must be refused'
print('Scan-first CLI requires combined mode; config check has no hardware effects')
