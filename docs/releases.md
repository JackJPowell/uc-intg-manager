# Releases and native builds

Push a `v<version>` tag to publish through **Integration Manager build**, which
calls `uc-intg-build` at `v1.0.1` with ty for Python type checking. Manual dispatch builds and validates without
publishing; this caller does not expose the shared workflow's `release-tag`
opt-in for manual publication. Keep `driver.json`, `pyproject.toml`, and the tag
consistent; the pre-push hook checks these. Update `CHANGELOG.md` first. The
shared workflow selects the matching changelog entry for release notes.

The integration name is inferred as `manager` from `uc-intg-manager`, and the
entrypoint is detected at `intg-manager/driver.py`. The driver ID stays
`intg_manager_driver` for in-place upgrades. Tag releases use the shared release
and Docker publishing defaults; stable releases update Docker `latest` while
prereleases do not.

The binary job runs natively on `ubuntu-22.04-arm` with Python from
`.python-version` and uv 0.13.10. Its glibc 2.35 baseline is older than the device's
glibc 2.38. Do not switch to Ubuntu 24.04 ARM (glibc 2.39). PyInstaller does not
bundle glibc; native libraries and the interpreter must also meet the baseline.
See [GitHub runner labels](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
and [PyInstaller compatibility guidance](https://www.pyinstaller.org/en/stable/usage.html#making-gnu-linux-apps-forward-compatible).

Build the React UI before packaging. The native build command is:

```bash
uv run --locked --no-dev --group build pyinstaller \
  --clean --onedir --strip --name intg-intg_manager_driver \
  --collect-all zeroconf --collect-all quart --collect-all hypercorn \
  --add-data 'intg-manager/static:static' intg-manager/driver.py
```

CI stages the complete onedir output, renames the executable to `bin/driver`, and
includes `driver.json` and a 90x90 icon. The archive is named
`uc-intg-manager-<version>-aarch64.tar.gz`; extraction puts metadata and `bin/`
directly in the destination. `intg_manager_driver.hash` retains the existing plain
`sha256sum` format (`<digest>  <archive basename>`). Downloaded assets are merged
into `release-assets` with a scoped artifact pattern.

Docker publishing runs concurrently, using the same lockfile and Python 3.14 for
`linux/amd64` and `linux/arm64`. QEMU is used only for this multi-platform image
build. Tag releases publish `v<version>` to
`ghcr.io/<repository-owner>/uc-intg-manager`. The GitHub release waits for both
builds. Production installs runtime dependencies only; development also installs
the dev group. The project runs from source rather than an installed wheel.

`dev/build-install-manager.sh REMOTE_HOST PIN` builds and immediately installs an
update on the supplied remote. Run it only on native Linux ARM64 with glibc 2.35.
For validation without installation, use the build command above or CI; do not run
the install script. Never tag, publish images, or create releases just to validate.

Before accepting a release:

- Run `git diff --check`, parse workflow YAML, check shell syntax, and run
  `docker compose -f dev/docker-compose.yml config`.
- Run `uv lock --check`, sync clean Python 3.14 environments for runtime, dev, and
  build groups, then run pytest, `ty check`, UI typechecking and the UI build.
- Build with PyInstaller and inspect the archive layout, executable mode, checksum,
  tag/manual metadata, and packaged static assets. Import modules with network
  access controlled; importing `driver` does not invoke its `main` function.
- Build both Dockerfiles. Check Python 3.14, driver imports, and dependency groups.
  Repeat development imports with the source bind-mounted at `/app`.
- Run ARM64 CI, inspect ELF architecture and required `GLIBC_*` symbol versions
  against the 2.35 build baseline, and test on an actual glibc 2.38 device. Build
  and verify both declared Docker architectures. A macOS build cannot establish
  Linux ABI compatibility or replace device testing.

## Local migration validation (2026-12-01)

Passed: 232 Python tests, 31 UI tests, mypy (36 files), UI typechecking/build,
`uv lock --check`, clean Python 3.14 runtime/dev/build installations, network-blocked
driver imports, runtime tool exclusion, workflow YAML and shell parsing,
`docker compose config`, and `git diff --check`. Tag/manual metadata, prerelease
classification, malformed-input rejection, and changelog extraction were checked.

A local macOS ARM64 PyInstaller build passed. Its archive was checked for direct
root layout, complete onedir libraries, SPA assets, executable permissions, the
90x90 icon and plain checksum format. The local icon check used macOS `sips`;
CI retains ImageMagick. The six selectively upgraded compiled packages have
Python 3.14 Linux wheels for both amd64 and arm64.

Both Docker build attempts were blocked by the unavailable Docker daemon. Image
imports, dependency groups inside containers, source bind-mount behavior, and
multi-platform image execution remain unverified. Linux ARM64 CI, ELF/glibc
baseline inspection, and testing on a glibc 2.38 device remain acceptance work.
No images, tags, or releases were published during local validation. The existing
project `.venv` was preserved; Python validation environments were under `/private/tmp`.
