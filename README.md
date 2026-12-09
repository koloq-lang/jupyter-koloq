# The Jupyter kernel of Koloq

`koloq_kernel` is a Jupyter kernel for Koloq: a wrapper kernel (`ipykernel`) that drives
`koloq-repl --json` (the `koloq-repl` specification, chapter 7). A notebook is one `koloq-repl` session:
what a cell declares serves the cells after it.

## What it needs

| | |
|---|---|
| `koloq-repl --json` | **protocol 1**, from a Koloq kit of **build 32** or later (`koloq-repl --version` gives the build) |
| Python | 3.10 or later, with `ipykernel` 6 and `jupyter_client` 7 or later |
| systems | macOS and Linux |

The kernel reads the greeting `koloq-repl --json` writes first (`{"koloq-repl": "<version> (build
<n>, ...)", "protocol": 1}`) and refuses, saying what to install, another protocol or a build
older than 32, the first Koloq kit. Within the protocol 1, a request or a key a newer kit
adds is optional: a newer kit still serves this kernel.

## What a cell gives

- A cell goes to `koloq-repl` whole (a `cell` request): `koloq-repl` cuts it into its entries as
  `:load` cuts a file and runs them one after the other.
- What the entries write reaches the cell's `stdout` and `stderr` as it comes (a streamed
  request), not when the entry ends.
- What an entry shows with the `display` module -- HTML, Markdown, an SVG or PNG image --
  is rendered in the cell (`display_data`).
- The value of the cell's last entry is its result, as `koloq-repl` shows it: `42 : int32`. The
  values of the entries before it are not shown.
- A compilation error stops the cell; it is the cell's error, each diagnostic with the cell's
  line and a caret under its column. An exception too, with its stack.
- The notebook's stop button interrupts the entry running; the session goes on.
- Tab completes the word before the cursor as `koloq-repl`'s editor does (a `complete` request);
  inspection (Shift-Tab) is `:doc` on the name under the cursor; the `:` commands of `koloq-repl`
  run as entries (`:type`, `:imports`, `:reset`...).

`cells.py` tells the notebook whether a cell is complete (its brackets, comments and strings
closed). What an entry shows comes after what the whole cell wrote, not between its lines.

## Its repository

It lives apart from the toolchain because it depends on the `koloq-repl --json` protocol, not on
the toolchain's sources. Its name on PyPI is `jupyter-koloq`.

`.github/workflows/ci.yml` installs the newest published kit with its install script, then
runs the tests on macOS and Linux, with Python 3.10 and 3.13, on each push and pull request,
and each week too: a new kit must still serve this kernel. It also builds the package and
checks it as PyPI will read it. `.github/workflows/release.yml` publishes the package on PyPI
when a tag `v<version>` is pushed, the version that of `pyproject.toml`.

## Install it

A Koloq kit first, which puts `koloq-repl` on the `PATH` (https://koloq.org/install). Then, in
the Python environment that runs Jupyter:

```
pip install jupyter-koloq
jupyter-koloq-install            # the kernel spec `koloq`, in this environment
```

`jupyter-koloq-install --user` installs the kernel spec for the user instead. The kernel
finds `koloq-repl` on the `PATH`, or at the path in `KOLOQ_REPL`. Pick the kernel **Koloq**
in Jupyter, or `jupyter console --kernel koloq`.

## Work on it

```
python -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m koloq_kernel.install          # the kernel spec `koloq`, in the venv
```

## Tests

```
.venv/bin/pip install -e ".[test]"
.venv/bin/python -m unittest discover -s tests
```

`test_cells.py` cuts cells without a kernel; `test_repl.py` checks the greeting of
`koloq-repl --json` (a stand-in script); `test_kernel.py` runs `jupyter_kernel_test`'s
conformance suite and the cells' messages on a real kernel; `test_notebook.py` runs
`examples/tour.ipynb` whole through `nbclient`.

## License

MIT or Apache-2.0, at your option: `LICENSE-MIT`, `LICENSE-APACHE`.
