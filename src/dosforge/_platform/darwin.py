"""macOS backend.

Disk work uses the same no-kernel pipeline as Windows: a pure-Python
MBR, ``mformat`` / ``mcopy`` against ``image@@offset``, and QEMU for
DOS versions whose installer has to run ``SYS``. There is no
``qemu-nbd`` and no sudo.

Tools come from ``PATH``. A thin GUI ``PATH`` still finds Homebrew,
MacPorts, ``~/.local/bin``, and the eXoDOS Toolkit runtime at
``~/.exodos-toolkit`` (or legacy ``~/.mister-dos-pack``) for qemu, mtools,
and cabextract installed with no admin password. ``qemu-system-i386`` on
Apple Silicon is TCG; HVF cannot run an i386 guest.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from ..models import BootMode, FreeDOSSource, MediaType
from .base import PlatformBackend


APP_NAME = "dosforge"

# Boot modes whose install runs inside QEMU (``requires_emulator_for_sys_install``).
_QEMU_SYS_BOOT_MODES = frozenset(
    {
        BootMode.COMPAQ2,
        BootMode.COMPAQ3,
        BootMode.COMPAQ331,
        BootMode.IBM8088,
        BootMode.MSDOS33,
        BootMode.MSDOS331,
        BootMode.MSDOS71,
        BootMode.PCDOS3,
        BootMode.PCDOS71,
    }
)


def _tool_directories() -> list[Path]:
    """Prefixes to search when ``PATH`` does not contain the tool."""

    home = Path.home()
    return [
        home / ".exodos-toolkit" / "prefix" / "bin",
        home / ".exodos-toolkit" / "bin",
        home / ".mister-dos-pack" / "prefix" / "bin",
        home / ".mister-dos-pack" / "bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/opt/local/bin"),
        home / ".local" / "bin",
    ]


class DarwinBackend(PlatformBackend):
    """macOS backend: no kernel mount, no NBD, no sudo."""

    name = "darwin"

    def state_dir(self) -> Path:
        return Path.home() / "Library" / "Application Support" / APP_NAME

    def tool_path(self, name: str) -> str:
        found = shutil.which(name)
        if found:
            return found
        for directory in _tool_directories():
            candidate = directory / name
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        return name

    @property
    def supports_kernel_mount(self) -> bool:
        return False

    @property
    def supports_nbd(self) -> bool:
        return False

    @property
    def requires_sudo_for_disk_ops(self) -> bool:
        return False

    @property
    def supports_external_file_manager(self) -> bool:
        return True

    def required_commands(
        self,
        *,
        media_type: MediaType,
        boot_mode: BootMode,
        freedos_source: FreeDOSSource,
    ) -> tuple[str, ...]:
        commands: list[str] = []
        if media_type is MediaType.VHD:
            commands.extend(("qemu-img", "mformat", "mcopy", "mmd"))
        if boot_mode is not BootMode.NONE:
            commands.extend(("mcopy", "mattrib"))
        if boot_mode in _QEMU_SYS_BOOT_MODES and media_type is MediaType.VHD:
            commands.extend(
                ("qemu-system-i386", "mformat", "mcopy", "mattrib", "mdir")
            )
        if boot_mode is BootMode.MSDOS71:
            # OSR2 Boot.img stores DOS utilities in ebd.cab. Windows uses
            # expand.exe; macOS expands that archive with cabextract.
            commands.append("cabextract")
        if boot_mode is BootMode.FREEDOS and freedos_source is FreeDOSSource.AUTO:
            commands.append("mcopy")
        return self._unique_preserving_order(commands)
