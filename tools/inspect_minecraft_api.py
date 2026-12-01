#!/usr/bin/env python3
"""Read signatures from the resolved Minecraft JAR; no game, native library or network is started."""
import argparse
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--jdk', type=Path, required=True)
args = p.parse_args()
root = Path(__file__).resolve().parents[1]
props = dict(line.split('=', 1) for line in (root / 'gradle.properties').read_text().splitlines() if '=' in line)
version = props['minecraft_version']
cache = Path(os.environ.get('GRADLE_USER_HOME', Path.home() / '.gradle')) / 'caches/fabric-loom'
candidates = [cache / version / 'minecraft-client.jar', *cache.glob(f'**/{version}/*.jar')]
mc = next((path for path in candidates if path.is_file() and
           'net/minecraft/client/server/IntegratedServer.class' in ZipFile(path).namelist()), None)
if mc is None:
    raise SystemExit(f'Resolved Minecraft {version} client JAR not found')
print(f'Inspecting Minecraft {version}: {mc.name}', flush=True)

def inspect(name, bytecode=False):
    return subprocess.check_output([str(args.jdk / 'bin/javap'), '-p', *(['-c'] if bytecode else []),
                                    '-classpath', str(mc), name], text=True)

for name in ['net.minecraft.client.server.IntegratedServer', 'com.mojang.blaze3d.platform.InputConstants',
             'com.mojang.blaze3d.platform.InputConstants$Type', 'net.minecraft.client.input.KeyEvent',
             'net.minecraft.client.input.InputWithModifiers']:
    result = inspect(name)
    if name.endswith('.InputConstants'):
        result = '\n'.join(line for line in result.splitlines()
                           if re.search(r'KEY_P;|CTRL|CONTROL|SHIFT|ALT|GUI|SUPER|MOD_|ENTER|RETURN|BACKSPACE|DELETE', line))
    print(result, flush=True)
with ZipFile(mc) as jar:
    for path in jar.namelist():
        if path.endswith('GuestCommandAccess.class'):
            print(inspect(path[:-6].replace('/', '.')), flush=True)
data = inspect('net.minecraft.world.level.storage.PrimaryLevelData', True)
lines = data.splitlines()
for i, line in enumerate(lines):
    if 'singleplayer_uuid' in line:
        print('\n'.join(lines[max(0, i - 2):i + 5]), flush=True)
integrated = inspect('net.minecraft.client.server.IntegratedServer', True)
for start, end in [('  public net.minecraft.server.permissions.LevelBasedPermissionSet getProfilePermissions(',
                    '  public boolean getGuestCommandAccess(')]:
    begin = integrated.find(start)
    finish = integrated.find(end, begin)
    if begin >= 0 and finish > begin:
        print(integrated[begin:finish], flush=True)
