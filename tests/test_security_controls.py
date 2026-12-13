"""Tests for receipt authentication: Ed25519 separation and HMAC key rotation.

Synthetic keys only. The Ed25519 tests need the ``cryptography`` package and are reported as
skipped without it; the HMAC test needs only the standard library.
"""
import base64
import hashlib
import hmac
import importlib.util
import json
import unittest

import helo_support as support  # puts memory/ on sys.path

import receipt_auth  # noqa: E402

HAVE_CRYPTOGRAPHY = importlib.util.find_spec("cryptography") is not None


def b64(raw):
    return base64.b64encode(raw).decode()


@unittest.skipUnless(HAVE_CRYPTOGRAPHY, "the cryptography package is not installed")
class Ed25519ReceiptTests(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private = Ed25519PrivateKey.generate()
        raw = private.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        public = private.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        env = support.helo_env(HELO_RECEIPT_ED25519_PUBLIC_KEYS_JSON=json.dumps({"k1": b64(public)}))
        env.start()
        self.addCleanup(env.stop)
        self.signed = receipt_auth.sign_ed25519(
            {"op_id": "helo-test", "status": "COMPLETED"}, b64(raw), "k1"
        )

    def test_signed_receipt_verifies(self):
        receipt_auth.verify(self.signed)

    def test_tampered_receipt_is_rejected(self):
        tampered = dict(self.signed, status="FAILED")
        with self.assertRaises(ValueError) as caught:
            receipt_auth.verify(tampered)
        self.assertEqual(str(caught.exception), "RECEIPT_AUTHENTICATION_FAILED")


class HmacKeyRotationTests(unittest.TestCase):
    def test_receipt_signed_with_the_new_key_verifies(self):
        keys = {"old": "11" * 32, "new": "22" * 32}
        with support.helo_env(HELO_RECEIPT_HMAC_KEYS_JSON=json.dumps(keys)):
            receipt = {
                "op_id": "rotation",
                "signature_algorithm": "hmac-sha256",
                "signing_key_id": "new",
            }
            receipt["receipt_hmac_sha256"] = hmac.new(
                bytes.fromhex("22" * 32),
                receipt_auth.canonical(receipt, {"receipt_hmac_sha256"}),
                hashlib.sha256,
            ).hexdigest()
            receipt_auth.verify(receipt)


if __name__ == "__main__":
    unittest.main()
