"""Tests for backend base, registry, and CommandResult."""

from __future__ import annotations

import pytest

from jobrunner.backends.base import Backend, CommandResult, get_backend, register_backend
from jobrunner.config.models import HostConfig


class TestCommandResult:
    def test_ok_success(self):
        r = CommandResult(command="echo hi", exit_code=0, stdout="hi\n", stderr="")
        assert r.ok is True

    def test_ok_failure(self):
        r = CommandResult(command="fail", exit_code=1, stdout="", stderr="error")
        assert r.ok is False

    def test_raise_on_error_passes_on_success(self):
        r = CommandResult(command="ok", exit_code=0, stdout="", stderr="")
        r.raise_on_error()

    def test_raise_on_error_raises_on_failure(self):
        r = CommandResult(command="bad", exit_code=127, stdout="", stderr="not found")
        with pytest.raises(RuntimeError, match="not found"):
            r.raise_on_error()

    def test_raise_on_error_custom_message(self):
        r = CommandResult(command="bad", exit_code=1, stdout="", stderr="err")
        with pytest.raises(RuntimeError, match="Custom failure"):
            r.raise_on_error("Custom failure")


class TestBackendRegistry:
    def test_ssh_registered(self):
        import jobrunner.backends.ssh  # noqa: F401

        cls = get_backend("ssh")
        assert cls.__name__ == "SSHBackend"

    def test_gcloud_registered(self):
        import jobrunner.backends.gcloud  # noqa: F401

        cls = get_backend("gcloud")
        assert cls.__name__ == "GCloudBackend"

    def test_huggingface_registered(self):
        import jobrunner.backends.huggingface  # noqa: F401

        cls = get_backend("huggingface")
        assert cls.__name__ == "HuggingFaceBackend"

    def test_unknown_backend_raises(self):
        with pytest.raises(KeyError, match="Unknown backend"):
            get_backend("nonexistent_backend_xyz")

    def test_register_custom_backend(self):
        class DummyBackend(Backend):
            def connect(self): pass
            def disconnect(self): pass
            def execute(self, command, **kwargs):
                return CommandResult(command=command, exit_code=0, stdout="", stderr="")
            def upload(self, local_path, remote_path): pass
            def download(self, remote_path, local_path): pass

        register_backend("dummy_test", DummyBackend)
        assert get_backend("dummy_test") is DummyBackend


class TestBackendContextManager:
    def test_context_manager_protocol(self):
        class TrackingBackend(Backend):
            def __init__(self, host):
                super().__init__(host)
                self.connected = False
                self.disconnected = False

            def connect(self):
                self.connected = True

            def disconnect(self):
                self.disconnected = True

            def execute(self, command, **kwargs):
                return CommandResult(command=command, exit_code=0, stdout="", stderr="")

            def upload(self, local_path, remote_path): pass
            def download(self, remote_path, local_path): pass

        host = HostConfig(name="t", hostname="t", user="u")
        backend = TrackingBackend(host)

        with backend as b:
            assert b.connected is True
            assert b.disconnected is False

        assert backend.disconnected is True
