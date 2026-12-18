#!/usr/bin/env python3
"""Stage the public x64 Windows tree and optionally write an unsigned ZIP.

Can be run on a build host with Python, Node, npm, curl and tar. A native
Windows smoke run is required to validate the resulting package.
"""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import zipfile

import stage_content
import prepare_course_packages
import prepare_runtimes as shared

ROOT = Path(__file__).resolve().parent.parent
WINDOWS_APP = ROOT / 'app/windows'
# The UI and backend are the Linux app's files, copied at build time like build_linux.py does.
# app/windows holds only what differs on Windows: its Electron main process and package files.
SHARED_APP = ROOT / 'app/linux'
SHARED_FILES = ['preload.cjs', 'backend.py', 'design.py', 'index.html', 'ui.css']
WINDOWS_FILES = ['package.json', 'main.cjs', 'renderer.js']
LOCK = ROOT / 'packaging/windows-runtimes-lock.json'
STAGE = ROOT / 'dist/windows-input'
RELEASE = STAGE / 'PracticeCode-windows-x86_64'


def extract(package, target, strip_components=1):
    archive = shared.download(package)
    target.mkdir(parents=True, exist_ok=True)
    if package['filename'].endswith('.zip'):
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                member = PurePosixPath(entry.filename)
                if member.is_absolute() or '..' in member.parts or any(':' in p or '\\' in p for p in member.parts):
                    raise ValueError(f'Unsafe archive member: {entry.filename}')
                parts = member.parts[strip_components:]
                if not parts:
                    continue
                destination = target.joinpath(*parts)
                if entry.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(entry) as src, destination.open('wb') as out:
                        shutil.copyfileobj(src, out)
    else:
        subprocess.run(['tar', '-xzf', str(archive), '-C', str(target),
                        '--strip-components', str(strip_components)], check=True)


def build(make_zip=False):
    packages = {p['name']: p for p in json.loads(LOCK.read_bytes())['packages']}
    npm = shutil.which('npm.cmd' if os.name == 'nt' else 'npm')
    if not npm:
        raise RuntimeError('Install Node.js/npm before building.')
    shared.CACHE.mkdir(parents=True, exist_ok=True)
    # Bundles app/linux/ui.js; its imports resolve from app/windows/node_modules (npm ci there).
    env = dict(os.environ, NODE_PATH=str(WINDOWS_APP / 'node_modules'))
    subprocess.run([npm, 'run', '--prefix', str(WINDOWS_APP), 'build'], check=True, env=env)
    if STAGE.exists():
        shutil.rmtree(STAGE)
    app = RELEASE / 'resources/app'
    app.mkdir(parents=True)
    for name in SHARED_FILES:
        shutil.copy2(SHARED_APP / name, app / name)
    for name in WINDOWS_FILES:
        shutil.copy2(WINDOWS_APP / name, app / name)
    shutil.copy2(ROOT / 'assets/practicecode-icon-v2.png', app / 'icon.png')
    bundle = RELEASE / 'resources/bundle'
    stage_content.stage(bundle / 'data', 'public')
    (bundle / 'scripts').mkdir()
    for name in ['runner.py', 'course_support.py', 'course_worker.py']:
        shutil.copy2(ROOT / 'scripts' / name, bundle / 'scripts' / name)
    shutil.copytree(prepare_course_packages.prepare('windows-x86_64'), bundle / 'course-packages/x86_64')

    runtimes = bundle / 'runtimes/x86_64'
    extract(packages['electron'], RELEASE, strip_components=0)
    (RELEASE / 'electron.exe').rename(RELEASE / 'PracticeCode.exe')
    (RELEASE / 'resources/default_app.asar').unlink(missing_ok=True)
    extract(packages['python'], runtimes / 'python')
    extract(packages['node'], runtimes / 'node')
    extract(packages['java'], runtimes / 'java')
    # GPL compliance: ship the corresponding OpenJDK source, same as the macOS/Linux bundles.
    sources = bundle / 'runtimes/sources'
    sources.mkdir(parents=True)
    source_package = next(p for p in json.loads(shared.LOCK.read_text())['packages'] if p['name'] == 'java-source')
    shutil.copy2(shared.download(source_package), sources / source_package['filename'])
    (bundle / 'runtimes/README.txt').write_text(
        'PracticeCode Windows runtimes: Python/SQLite (PSF), Node (MIT), Temurin OpenJDK '
        '(GPLv2 + Classpath Exception). Original vendor '
        'notices remain in each distribution; corresponding OpenJDK source is in sources/. '
        'URLs and SHA-256 checksums are in manifest.json.\n')
    shutil.copy2(LOCK, RELEASE / 'runtime-lock.json')
    shutil.copy2(ROOT / 'packaging/Windows Read Me.txt', RELEASE / 'Read Me.txt')
    (runtimes / 'manifest.json').write_bytes(LOCK.read_bytes())
    print('Prepared Windows inputs:', STAGE)
    if make_zip:
        result = shutil.make_archive(str(ROOT / 'dist/PracticeCode-windows-x86_64'), 'zip',
                                     root_dir=STAGE, base_dir=RELEASE.name)
        print('Unsigned Windows ZIP:', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', action='store_true', help='Create the unsigned Windows ZIP locally')
    build(parser.parse_args().zip)
