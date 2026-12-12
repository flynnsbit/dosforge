"""macOS backend tests. They do not need qemu or DOS media."""

from __future__ import annotations

import stat
from pathlib import Path

from dosforge._platform import DarwinBackend, LinuxBackend, get_backend
from dosforge._platform import darwin as darwin_mod
from dosforge.capabilities import ui_capabilities
from dosforge.models import BootMode, FreeDOSSource, MediaType


class _FakeBackend:
    def __init__(self) -> None:
        self.supports_kernel_mount = False
        self.requires_sudo_for_disk_ops = False


class _FakeManager:
    def __init__(self) -> None:
        self.backend = _FakeBackend()


def test_darwin_backend_has_no_kernel_mount_nbd_or_sudo():
    backend = DarwinBackend()
    assert backend.name == "darwin"
    assert backend.supports_kernel_mount is False
    assert backend.supports_nbd is False
    assert backend.requires_sudo_for_disk_ops is False
    assert backend.supports_external_file_manager is True


def test_darwin_state_dir_is_application_support():
    state = DarwinBackend().state_dir()
    assert state == Path.home() / "Library" / "Application Support" / "dosforge"


def test_darwin_required_commands_for_msdos71_skip_linux_tools():
    cmds = DarwinBackend().required_commands(
        media_type=MediaType.VHD,
        boot_mode=BootMode.MSDOS71,
        freedos_source=FreeDOSSource.LOCAL,
    )
    assert "qemu-img" in cmds
    assert "qemu-system-i386" in cmds
    assert "mformat" in cmds
    assert "mcopy" in cmds
    assert "cabextract" in cmds
    for linux_only in ("sudo", "mount", "umount", "qemu-nbd", "parted", "mkfs.fat"):
        assert linux_only not in cmds


def test_darwin_non_bootable_vhd_does_not_require_qemu_system():
    cmds = DarwinBackend().required_commands(
        media_type=MediaType.VHD,
        boot_mode=BootMode.NONE,
        freedos_source=FreeDOSSource.LOCAL,
    )
    assert "qemu-img" in cmds
    assert "qemu-system-i386" not in cmds
    assert "cabextract" not in cmds


def test_tool_path_searches_prefixes_when_path_misses(monkeypatch, tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "qemu-img"
    tool.write_text("#!/bin/sh\n", encoding="utf-8")
    tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setattr(darwin_mod, "_tool_directories", lambda: [bin_dir])
    monkeypatch.setattr(darwin_mod.shutil, "which", lambda name: None)
    assert DarwinBackend().tool_path("qemu-img") == str(tool)


def test_tool_path_unknown_name_stays_bare():
    assert DarwinBackend().tool_path("not-a-real-dosforge-tool") == "not-a-real-dosforge-tool"


def test_get_backend_on_darwin_is_darwin(monkeypatch):
    import dosforge._platform as platform_mod

    monkeypatch.setattr(platform_mod.sys, "platform", "darwin")
    platform_mod._reset_backend_for_tests()
    try:
        backend = get_backend()
        assert isinstance(backend, DarwinBackend)
        assert get_backend() is backend
    finally:
        platform_mod._reset_backend_for_tests()


def test_get_backend_on_linux_stays_linux(monkeypatch):
    import dosforge._platform as platform_mod

    monkeypatch.setattr(platform_mod.sys, "platform", "linux")
    platform_mod._reset_backend_for_tests()
    try:
        assert isinstance(get_backend(), LinuxBackend)
    finally:
        platform_mod._reset_backend_for_tests()


def test_darwin_ui_shows_mtools_and_hides_mount():
    result = ui_capabilities(_FakeManager(), platform="darwin")
    assert result.supports_mount is False
    assert result.supports_mtools_image_tools is True
    assert result.supports_privilege_diagnostics is False
    assert result.mount_requires_admin_hint is False


def test_tool_path_ignores_non_executable(monkeypatch, tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "qemu-img"
    tool.write_text("nope", encoding="utf-8")
    monkeypatch.setattr(darwin_mod, "_tool_directories", lambda: [bin_dir])
    monkeypatch.setattr(darwin_mod.shutil, "which", lambda name: None)
    assert DarwinBackend().tool_path("qemu-img") == "qemu-img"
