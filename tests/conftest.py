# ABOUTME: Shared fixtures for SDK tests — fake providers and registry cleanup.
# ABOUTME: Every test runs against a clean runtime registry.

import pytest

from trakbridge_sdk import runtime


class FakeEncryptor:
    """In-memory ConfigEncryptor test double using a reversible prefix."""

    def encrypt_value(self, value):
        return f"enc:{value}"

    def decrypt_value(self, encrypted_value):
        return str(encrypted_value).removeprefix("enc:")

    def encrypt_config(self, config, sensitive_fields):
        return {
            k: (self.encrypt_value(v) if k in sensitive_fields and v else v)
            for k, v in config.items()
        }

    def decrypt_config(self, config, sensitive_fields):
        return {
            k: (self.decrypt_value(v) if k in sensitive_fields and v else v)
            for k, v in config.items()
        }


@pytest.fixture(autouse=True)
def clean_registry():
    runtime.reset()
    yield
    runtime.reset()


@pytest.fixture
def fake_encryptor():
    encryptor = FakeEncryptor()
    runtime.configure(encryption=lambda: encryptor)
    return encryptor
