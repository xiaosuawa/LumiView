# Contributing to LumiView

Thank you for your interest in contributing! LumiView is in early development, and we welcome feedback, bug reports, and thoughtful PRs.

**Before starting any significant work**, please open a [Discussion](https://github.com/xiaosuawa/LumiView/discussions) or [Issue](https://github.com/xiaosuawa/LumiView/issues) to align on the approach. Unsolicited PRs that touch the public API may not be merged if they conflict with the planned direction.

## Ways to Contribute

### 🐛 Bug Reports

- Check existing [Issues](https://github.com/xiaosuawa/LumiView/issues) first
- Include: OS + version, Python version, `lumiview` version, minimal repro code
- **Include logs**: run the repro with DEBUG logging enabled and paste
  the relevant output:

  ```python
  import logging

  logging.getLogger("lumiview").setLevel(logging.DEBUG)
  ```

  The `lumiview.*` log tree covers window / tray lifecycle and event
  dispatch — it usually pinpoints the issue faster than the repro alone.

### 💡 Feature Ideas

- Use [Discussions](https://github.com/xiaosuawa/LumiView/discussions) for brainstorming
- Tell us about your use case — it helps us prioritize

### 📖 Examples & Documentation

- Improvements to the [`examples/`](examples/) directory are always welcome
- Docstring improvements and typo fixes don't need prior discussion

### 🔧 Code Contributions

1. **Discuss first** — open an issue or discussion for anything beyond small fixes
2. **Follow existing patterns** — match the code style, type annotations, and docstring conventions
3. **Keep PRs focused** — one thing per PR

## Development Setup

```bash
# Clone and install dev dependencies
git clone https://github.com/xiaosuawa/LumiView.git
cd lumiview
pip install maturin

# The page-side JS client is generated (not committed) — Node 18+ required
npm --prefix js install
npm --prefix js run build

# Build and install in debug mode
maturin develop

# Run an example
python examples/hello_world.py
```

`npm --prefix js run build` writes `python/lumiview/_bridge_client.py` (git-ignored) and the npm package artifacts into `js/dist` (`js/dist` is the payload of the `lumiview` npm package; never commit it). Re-run it after changing anything under `js/src`.

## Testing

```bash
python -m pytest -q                              # full suite (opens real windows)
python -m pytest tests/test_bridge_unit.py tests/test_events_unit.py \
    tests/test_public_api_unit.py tests/test_serve_unit.py \
    tests/test_task_unit.py tests/test_thread_safety_unit.py -q
npm --prefix js test                             # page-side client (Node)
```

`tests/test_*_unit.py` never creates a WebView. `tests/test_scenarios.py` runs
`tests/scenarios/<name>.py` in a child process and opens real windows, so it needs
WebView2 / WKWebView / WebKitGTK and a display (on Linux, run it under Xvfb).

## Linting & Formatting

CI ([`lint.yml`](.github/workflows/lint.yml)) enforces the checks below:

```bash
pip install ruff==0.17.8

ruff check .                        # Python lint (unused imports, import order, ...)
ruff format .                       # apply Python formatting
ruff format --check .               # what CI runs

cargo fmt --all --check
cargo clippy --all-targets --locked -- -D warnings
npm --prefix js run typecheck
```

## Releasing

Release tags are `v<version>` (for example `v0.2.0`) and must match the version stamped in `pyproject.toml`, `Cargo.toml`, `js/package.json` and `python/lumiview/__init__.py`; `.github/scripts/check_versions.py` enforces this.

- `build.yml` builds the platform wheels/sdist and publishes them to PyPI via Trusted Publishing.
- `npm-publish.yml` builds and tests `js/`, then publishes the `lumiview` npm package via npm Trusted Publishing (GitHub OIDC) with provenance. No `NPM_TOKEN` secret is involved. It runs on `v*` tags and can also be started manually from the `main` branch (Actions → Publish npm package → Run workflow) for the first publish or a retry.

The npm package already exists on the registry (the `0.0.0` bootstrap release), so the trusted publisher only needs to be configured once in the package settings: GitHub Actions, repository `xiaosuawa/LumiView`, workflow `npm-publish.yml`, and no environment. Pre-releases use the `next` dist-tag once `latest` points at a stable release; while `latest` is still the bootstrap stub, a pre-release updates `latest` so `npm install lumiview` resolves to something usable.

## Documentation

User docs live in `docs/` — English `*.md` and Chinese `*.zh.md` side by side. Keep
both versions in sync.

## Project Structure

```
src/              Rust bindings (PyO3 + tao + wryview)
python/lumiview/ Python layer (App, Window, Bridge, Task, serve)
js/               Page-side TypeScript client (injected + typed npm facade)
docs/             User docs (English `*.md`, Chinese `*.zh.md`)
examples/         Runnable example scripts
```

## Code Style

- Python: Ruff (`ruff check` + `ruff format`, 88 columns); follow existing type annotation patterns (all public APIs are typed)
- Rust: standard `cargo fmt` + `cargo clippy` (warnings are errors in CI)
- TypeScript: `npm --prefix js run typecheck` (unused locals and parameters are errors)
- Docstrings: Google-style for Python, `///` for Rust

## License

By contributing, you agree that your contributions will be licensed under the [MPL-2.0](LICENSE).
