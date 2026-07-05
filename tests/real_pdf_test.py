"""End-to-end test against the real bank-statement PDFs.

Reads the PDFs from a folder, exercises the full feature set (edit, sign, crop,
merge, encrypt, multi-threaded password recovery) and writes the results back
into a ``PixelPDF_Test_Output`` subfolder so nothing original is overwritten.

Run:  python tests\\real_pdf_test.py "C:\\MahaSecure\\MahaSecure\\AppDownloads"
"""
from __future__ import annotations

import glob
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fitz  # noqa: E402

DEFAULT_DIR = r"C:\MahaSecure\MahaSecure\AppDownloads"


def make_signature_png(path: str) -> None:
    """Create a simple transparent-background 'signature' PNG."""
    doc = fitz.open()
    page = doc.new_page(width=300, height=120)
    page.insert_text((20, 70), "Sagar", fontsize=40, color=(0, 0, 0.6))
    pix = page.get_pixmap(alpha=True, matrix=fitz.Matrix(2, 2))
    pix.save(path)
    doc.close()


def main() -> None:
    src_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR
    pdfs = sorted(glob.glob(os.path.join(src_dir, "*.pdf")))
    if not pdfs:
        print(f"No PDFs found in {src_dir}")
        return
    out_dir = os.path.join(src_dir, "PixelPDF_Test_Output")
    os.makedirs(out_dir, exist_ok=True)
    print(f"Source: {src_dir}\nFound {len(pdfs)} PDF(s). Output -> {out_dir}\n")

    from pdf_editor.core.pdf_model import PdfDocumentModel
    from pdf_editor.core.security import save_encrypted, probe_encryption
    from pdf_editor.core import password_recovery as pr

    # 1) Edit + sign + crop the first statement -> save a copy.
    first = pdfs[0]
    model = PdfDocumentModel(path=first)
    print(f"[1] Editing {model.name}: {model.page_count} page(s)")
    sig = os.path.join(out_dir, "signature.png")
    make_signature_png(sig)
    model.add_image_overlay(0, sig, fitz.Rect(360, 60, 540, 130))
    model.add_text_overlay(0, "Verified by PixelPDF", (60, 60), fontsize=12,
                           color=(0.7, 0, 0))
    model.rotate_pages([0], 0)  # no-op rotation to ensure path works
    edited = os.path.join(out_dir, "01_edited_signed.pdf")
    model.save_plain(edited)
    assert os.path.getsize(edited) > 0
    print(f"    -> saved {os.path.basename(edited)}")

    # 2) Merge all statements in order.
    from pdf_editor.core.session import Session
    session = Session()
    for p in pdfs:
        session.add_document(p)
    merged = session.merge(name="Merged.pdf")
    merged_path = os.path.join(out_dir, "02_merged_all.pdf")
    merged.save_plain(merged_path)
    print(f"[2] Merged {len(pdfs)} statements -> {os.path.basename(merged_path)} "
          f"({merged.page_count} pages)")

    # 3) Protect (encrypt) a copy with a 4-digit password.
    plain = PdfDocumentModel(path=first)
    locked_path = os.path.join(out_dir, "03_protected.pdf")
    save_encrypted(plain.to_bytes(), locked_path, user_password="4271")
    probe = probe_encryption(locked_path)
    assert probe["needs_password"], "protected file should require a password"
    print(f"[3] Encrypted copy -> {os.path.basename(locked_path)} "
          f"(needs_password={probe['needs_password']})")

    # 4) Multi-threaded brute-force recovery of that password (numeric 1-4).
    print("[4] Brute-forcing the 4-digit password (numeric, multi-process)\u2026")
    cfg = {"mode": "charset", "charset": pr.CHARSETS["digits"],
           "min_len": 1, "max_len": 4, "try_common": True}
    start = time.monotonic()
    found = _crack(locked_path, cfg, workers=os.cpu_count() or 4)
    elapsed = time.monotonic() - start
    assert found == "4271", f"recovery failed (got {found})"
    print(f"    -> recovered password '{found}' in {elapsed:.1f}s")

    # 5) Unlock with the recovered password and save an unprotected copy.
    locked_model = PdfDocumentModel(path=locked_path)
    assert locked_model.authenticate(found), "authenticate with recovered pw failed"
    unlocked_path = os.path.join(out_dir, "04_unlocked.pdf")
    locked_model.save_plain(unlocked_path)
    assert not probe_encryption(unlocked_path)["needs_password"]
    print(f"[5] Unlocked & saved -> {os.path.basename(unlocked_path)}")

    print("\nAll real-PDF tests passed. Artefacts written to:")
    print(f"  {out_dir}")


def _crack(path: str, cfg: dict, workers: int) -> str | None:
    batches = pr.chunked(pr.build_generator(cfg), 500)
    found = None
    with ProcessPoolExecutor(max_workers=workers, initializer=pr._init_worker,
                             initargs=(path,)) as ex:
        inflight = set()
        for _ in range(workers * 2):
            b = next(batches, None)
            if b is None:
                break
            inflight.add(ex.submit(pr._try_batch, b))
        while inflight and found is None:
            done, inflight = wait(inflight, timeout=10, return_when=FIRST_COMPLETED)
            for fut in done:
                pw, _, _ = fut.result()
                if pw:
                    found = pw
                    break
            if found is not None:
                break
            while len(inflight) < workers * 2:
                b = next(batches, None)
                if b is None:
                    break
                inflight.add(ex.submit(pr._try_batch, b))
    return found


# pr is imported inside main(); expose at module level for _crack.
from pdf_editor.core import password_recovery as pr  # noqa: E402


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    main()
