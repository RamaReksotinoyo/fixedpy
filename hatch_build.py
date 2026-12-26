"""Custom Hatchling build hook to emit platform-specific wheels.

Because fixedpy bundles a compiled Odin shared library (.dylib/.so/.dll) accessed
via the C ABI (ctypes), each wheel is OS/CPU-specific but works across all
Python 3.12+ versions (``py3-none-<platform>``).
"""

import os
from pathlib import Path
import platform
import sysconfig

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


def _expected_lib_name() -> str:
    system = platform.system()
    if system == "Darwin":
        return "libfixedpy.dylib"
    if system == "Windows":
        return "fixedpy.dll"
    return "libfixedpy.so"


def _platform_tag() -> str:
    override = os.environ.get("FIXEDPY_WHEEL_PLAT")
    if override:
        return override

    system = platform.system()
    machine = platform.machine().lower()
    if system == "Darwin":
        if machine == "arm64":
            return "macosx_11_0_arm64"
        return "macosx_10_15_x86_64"
    if system == "Windows":
        return "win_amd64" if machine in ("amd64", "x86_64") else f"win_{machine}"

    raw = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    return raw


class CustomBuildHook(BuildHookInterface):
    def initialize(self, version: str, build_data: dict) -> None:
        if self.target_name != "wheel":
            return

        lib_path = Path(self.root) / "fixedpy" / "_native" / _expected_lib_name()
        if not lib_path.exists():
            raise RuntimeError(
                f"Missing compiled Odin library at {lib_path}. "
                "Build it first (e.g. `make build`) before running `uv build`."
            )

        build_data["pure_python"] = False
        build_data["tag"] = f"py3-none-{_platform_tag()}"
