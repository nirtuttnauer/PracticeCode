# Windows x64 guided-preview draft

Public PracticeCode only. Local work based on `290e69ce2fa5fa73a2df65e86a4312813b481bf0`. It adds the Windows Electron app without changing the macOS or Linux app sources. `app/windows` holds only what differs on Windows (`main.cjs` and the package files); `scripts/build_windows.py` copies the UI and backend from `app/linux` at build time and bundles `app/linux/ui.js`, so both apps ship the same UI. Windows carries the same Chunked guide and local-save flow. This is not a release or a claim of Windows support.

## Build and test

With Node/npm, Python 3.12, curl and tar available:

```sh
npm ci --no-audit --no-fund --prefix app/windows
python -X utf8 scripts/build_windows.py --zip
python -X utf8 scripts/audit_public_bundle.py --data dist/windows-input/PracticeCode-windows-x86_64/resources/bundle/data
```

The build verifies the pinned vendor downloads and 48 Windows-targeted wheels and stages public original course content only. It produces an unsigned local `dist/PracticeCode-windows-x86_64.zip` with `PracticeCode.exe` and bundled Python, Node and Temurin. No artifact is published. The Windows app uses `%LOCALAPPDATA%\PracticeCode` for saved work; the smoke test uses a separate temporary profile. Shared runner changes add Windows process-tree cleanup and portable pytest configuration. Job Objects are for process lifecycle, not an isolation sandbox; Unix CPU and file-size rlimits have no equivalent here.

`.github/workflows/windows.yml` runs the build, public-data audit and smoke on the standard `windows-2025` GitHub runner. It targets same-repository, non-draft PRs to `main` changing one of the listed build inputs, and supports authorized manual dispatch once on the default branch. There is no push trigger, publish step, release, installer signing, cache, artifact upload or write-permission token.

On a disposable Windows administrator VM, set `RUNNER_TEMP` to a scratch directory and run `tests/windows_guided_ci.ps1` after the build. Do not run it on a personal workstation. The test extracts the ZIP and uses stock Electron of the same pinned version as the ZIP to load the unmodified staged main/preload, renderer, Python bundle and data. It blocks outbound connections for both Electron binaries and bundled Python with active Windows Firewall rules, then removes the rules. This checks app/Python egress for the exercise, not blanket network isolation of the host. It runs three independent app launches against one temporary profile:

1. Click Start challenge on a fresh launch. Confirm the starter fails all seven required checks. Edit Chunked in the editor and wait for autosave.
2. Reopen the app, use Continue challenge, verify the saved code is in the editor, and get 7/7.
3. Reopen again, confirm saved code and Solved status, and confirm the guide is no longer shown.

## Evidence and limits

- Built the unsigned ZIP on Linux, inspected the expected Windows executables and audited the staged public data: 231 original steps, zero imported problems/playlists. All four included runtime archives match vendor checksums, and all 48 wheel hashes match PyPI.
- The three-phase Electron UI test passed on Linux using Linux Electron and Python, a Linux wheel target and a test-only `--no-sandbox` flag. Inspected a Linux UI screenshot. These are cross-platform checks; they do not validate the Windows firewall, launcher, Win32 process cleanup, or default save location.
- The existing 17 Python tests passed on Linux; the workflow passed actionlint. This does not replace running the workflow on Windows.
- Before any release, review the patch and get a green run on the native Windows runner. Manually double-click the untouched unsigned `PracticeCode.exe` on a clean Windows VM, verify the default save path and the usual launch prompts, then decide on installer/signing. C++, Windows ARM64 and broader runtime/course coverage are not included in the smoke or claimed as supported.
