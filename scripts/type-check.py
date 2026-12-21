#!/usr/bin/env python3

"""
Type-check the packages in the `repositories` directory with basedpyright.

Sublime Text runs each package in the plugin host of the Python version in the `.python-version` file of the package.
basedpyright reads the standard library stubs for a single Python version, the one of the whole run, so an
`executionEnvironments` entry with its own `pythonVersion` does not make names like `typing.override` available.
The script therefore runs basedpyright once for each Python version, with the packages of that version. A package
without a `.python-version` file is checked with the `pythonVersion` of `repositories/pyproject.toml`.

Run it from the `repositories` directory, in its uv environment:

    uv run python -B ../scripts/type-check.py [NAME ...]

Give the names of directories in `repositories` to check only those packages.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPOSITORIES_DIR = Path(__file__).resolve().parent.parent / 'repositories'
PYTHON_VERSION_RE = re.compile(r'^3\.\d+$')


def get_default_python_version() -> str:
    pyproject = tomllib.loads((REPOSITORIES_DIR / 'pyproject.toml').read_text(encoding='utf-8'))
    return pyproject['tool']['pyright']['pythonVersion']


def get_python_version(package_dir: Path, default: str) -> str:
    version_file = package_dir / '.python-version'
    if not version_file.is_file():
        return default
    version = version_file.read_text(encoding='utf-8').strip()
    if not PYTHON_VERSION_RE.match(version):
        print(f'Warning: {package_dir.name}/.python-version has {version!r}, checking it with Python {default}')
        return default
    return version


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split('.'))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Type-check the packages in the repositories directory, each with the Python version of its '
        'plugin host.',
    )
    parser.add_argument(
        'names',
        metavar='NAME',
        nargs='*',
        help='Directory in repositories to check. The default is all of them.',
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.names:
        package_dirs = [REPOSITORIES_DIR / name for name in args.names]
        if missing := [path.name for path in package_dirs if not path.is_dir()]:
            raise SystemExit(f"Error: not in {REPOSITORIES_DIR}: {', '.join(missing)}")
    else:
        package_dirs = [path for path in REPOSITORIES_DIR.iterdir() if path.is_dir() and not path.name.startswith('.')]

    default_version = get_default_python_version()
    groups: dict[str, list[str]] = {}
    for package_dir in sorted(package_dirs, key=lambda path: path.name.lower()):
        groups.setdefault(get_python_version(package_dir, default_version), []).append(package_dir.name)

    failed = False
    # Check the packages of the default version first, because those are most of them, LSP included.
    for version in sorted(groups, key=lambda version: (version != default_version, version_key(version))):
        names = groups[version]
        summary = ', '.join(names) if len(names) <= 10 else f'{len(names)} packages'
        print(f'Type-checking with Python {version}: {summary}', flush=True)
        result = subprocess.run(['basedpyright', '--pythonversion', version, *names], cwd=REPOSITORIES_DIR)
        failed = failed or result.returncode != 0
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
