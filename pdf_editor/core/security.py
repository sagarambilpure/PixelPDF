"""Encryption helpers for saving PDFs with / without a password.

PyMuPDF handles editing & rendering; pikepdf is used for writing robust,
widely-compatible AES-256 encrypted output.
"""
from __future__ import annotations

import io

import pikepdf


def save_encrypted(pdf_bytes: bytes, out_path: str, user_password: str,
                   owner_password: str = "", allow_printing: bool = True,
                   allow_copy: bool = True, allow_modify: bool = True) -> None:
    """Write ``pdf_bytes`` to ``out_path`` encrypted with AES-256 (R6)."""
    owner = owner_password or user_password
    permissions = pikepdf.Permissions(
        extract=allow_copy,
        modify_annotation=allow_modify,
        modify_assembly=allow_modify,
        modify_form=allow_modify,
        modify_other=allow_modify,
        print_lowres=allow_printing,
        print_highres=allow_printing,
    )
    with pikepdf.open(io.BytesIO(pdf_bytes)) as pdf:
        pdf.save(
            out_path,
            encryption=pikepdf.Encryption(
                owner=owner, user=user_password, R=6, allow=permissions
            ),
        )


def probe_encryption(path: str) -> dict:
    """Return a small dict describing a file's encryption state (best-effort)."""
    import fitz

    info = {"encrypted": False, "needs_password": False, "error": None}
    try:
        doc = fitz.open(path)
        info["encrypted"] = bool(doc.is_encrypted)
        info["needs_password"] = bool(doc.needs_pass)
        doc.close()
    except Exception as exc:  # pragma: no cover - defensive
        info["error"] = str(exc)
    return info
