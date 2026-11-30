"""Setuptools hooks that force a platform wheel for the bundled native library."""

import os

from setuptools import setup

try:  # setuptools >= 70 vendors the command
    from setuptools.command.bdist_wheel import bdist_wheel as _bdist_wheel
except ImportError:  # pragma: no cover - older toolchains
    from wheel.bdist_wheel import bdist_wheel as _bdist_wheel


class bdist_wheel(_bdist_wheel):
    def finalize_options(self):
        super().finalize_options()
        # The wheel ships a platform-specific native library, so it is not pure.
        self.root_is_pure = False

    def get_tag(self):
        _python, _abi, platform = super().get_tag()
        platform = os.environ.get("QUIREWISE_WHEEL_PLATFORM", platform)
        return "py3", "none", platform


setup(cmdclass={"bdist_wheel": bdist_wheel})
