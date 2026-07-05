"""Smoke tests for PixelPDF.

Run with:  .venv\\Scripts\\python.exe tests\\smoke_test.py

Covers the core PDF engine, the encryption helpers, the password-recovery
engine (including a real multi-process crack), and headless construction of the
full Qt widget tree.
"""
from __future__ import annotations

import multiprocessing
import os
import sys
import tempfile
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

# Make the project importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fitz  # noqa: E402


def make_sample_pdf(path: str, pages: int = 5) -> None:
    doc = fitz.open()
    for i in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 100), f"Page {i + 1}", fontsize=28)
    doc.save(path)
    doc.close()


def make_sample_png(path: str, size: int = 120) -> None:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, size, size), False)
    pix.set_rect(fitz.IRect(0, 0, size, size), (30, 120, 220))
    pix.save(path)


def test_core(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    from pdf_editor.core.session import Session

    sample = os.path.join(tmp, "sample.pdf")
    make_sample_pdf(sample, 5)

    model = PdfDocumentModel(path=sample)
    assert model.unlocked and model.page_count == 5, "open/page_count failed"

    model.reorder([4, 3, 2, 1, 0])
    assert model.page_count == 5, "reorder changed page count"

    model.rotate_pages([0], 90)
    assert model.page_rotation(0) == 90, "rotation not applied"

    model.duplicate_pages([0])
    assert model.page_count == 6, "duplicate failed"

    model.delete_pages([0])
    assert model.page_count == 5, "delete failed"

    model.insert_blank_page(model.page_count)
    assert model.page_count == 6, "insert blank failed"

    out = os.path.join(tmp, "edited.pdf")
    model.save_plain(out)
    assert os.path.getsize(out) > 0, "save_plain produced empty file"

    # Merge two docs via a session.
    session = Session()
    session.add_document(sample)
    session.add_document(sample)
    merged = session.merge()
    assert merged.page_count == 10, f"merge expected 10, got {merged.page_count}"
    print("[ok] core PDF engine (open/reorder/rotate/duplicate/delete/blank/save/merge)")


def test_images_and_crop(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    from pdf_editor.core.session import Session
    import fitz as _fitz

    sample = os.path.join(tmp, "sample.pdf")
    make_sample_pdf(sample, 3)
    png = os.path.join(tmp, "sig.png")
    make_sample_png(png)

    model = PdfDocumentModel(path=sample)
    start = model.page_count

    # Image overlay (signature stamp).
    model.add_image_overlay(0, png, _fitz.Rect(100, 100, 250, 200))
    images = model.page(0).get_images()
    assert images, "image overlay did not add an image to the page"

    # Text overlay (typed signature).
    model.add_text_overlay(0, "Signed", (120, 300), fontsize=16)

    # Shapes (rect / ellipse / line).
    model.add_shape(0, "rect", _fitz.Rect(60, 60, 200, 140), color=(1, 0, 0))
    model.add_shape(0, "ellipse", _fitz.Rect(60, 160, 200, 240),
                    color=(0, 0, 1), fill=(1, 1, 0))
    model.add_shape(0, "line", _fitz.Rect(60, 260, 300, 400), color=(0, 0.5, 0))

    # Insert image as a new page.
    model.insert_image_as_page(png)
    assert model.page_count == start + 1, "insert_image_as_page did not add a page"

    # Crop the first page to a sub-rectangle.
    before = model.page(0).rect.width
    model.crop_page(0, _fitz.Rect(50, 50, 400, 700))
    after = model.page(0).rect.width
    assert after < before, "crop did not reduce the page width"

    # Images -> new PDF.
    session = Session()
    new_pdf = session.images_to_pdf([png, png])
    assert new_pdf.page_count == 2, "images_to_pdf should create one page per image"
    print("[ok] images/signature/text/shapes/crop/images\u2192pdf")


def test_undo_redo_revert(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    import fitz as _fitz

    sample = os.path.join(tmp, "sample.pdf")
    make_sample_pdf(sample, 4)
    model = PdfDocumentModel(path=sample)
    assert model.page_count == 4

    # Delete a page, then undo/redo.
    model.delete_pages([0])
    assert model.page_count == 3, "delete failed"
    assert model.can_undo and not model.can_redo
    assert model.undo() and model.page_count == 4, "undo delete failed"
    assert model.can_redo
    assert model.redo() and model.page_count == 3, "redo delete failed"

    # Rotate, then undo restores rotation.
    rot_before = model.page_rotation(0)
    model.rotate_pages([0], 90)
    assert model.page_rotation(0) == (rot_before + 90) % 360
    model.undo()
    assert model.page_rotation(0) == rot_before, "undo rotate failed"

    # Revert to original after several edits.
    model.rotate_pages([0], 90)
    model.delete_pages([1])
    assert model.revert_to_original(), "revert failed"
    assert model.page_count == 4, "revert did not restore page count"
    print("[ok] undo / redo / revert-to-original")


def test_editable_text(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    import fitz as _fitz

    sample = os.path.join(tmp, "sample.pdf")
    make_sample_pdf(sample, 1)
    model = PdfDocumentModel(path=sample)

    model.add_text_annot(0, _fitz.Rect(100, 100, 300, 140), "Hello",
                         fontsize=20, color=(1, 0, 0), font="Times")
    items = model.list_text_annots(0)
    assert len(items) == 1, f"expected 1 text item, got {len(items)}"
    assert items[0]["text"] == "Hello", "text content not stored"
    assert items[0]["font"] == "Times", "font metadata not round-tripped"

    xref = items[0]["xref"]
    model.update_text_annot(0, xref, "Goodbye", 24, (0, 0, 1), "Courier")
    items = model.list_text_annots(0)
    assert items[0]["text"] == "Goodbye", "text update failed"
    assert items[0]["font"] == "Courier", "font update failed"

    model.delete_text_annot(0, items[0]["xref"])
    assert len(model.list_text_annots(0)) == 0, "text delete failed"
    print("[ok] re-editable text (add / list / update / delete)")


def test_page_revert_and_compress(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    import fitz as _fitz

    sample = os.path.join(tmp, "sample.pdf")
    make_sample_pdf(sample, 4)
    model = PdfDocumentModel(path=sample)

    # Rotate page 2, then revert only that page.
    model.rotate_pages([2], 90)
    assert model.page_rotation(2) == 90
    assert model.can_revert_page(2), "page 2 should be revertible"
    assert model.revert_page(2), "revert_page failed"
    assert model.page_rotation(2) == 0, "revert_page did not restore rotation"

    # Origin tracking survives reorder + delete.
    model.reorder([3, 2, 1, 0])
    model.delete_pages([0])
    # Newly inserted pages are not revertible.
    model.insert_blank_page(model.page_count)
    assert not model.can_revert_page(model.page_count - 1), "blank page should not be revertible"

    # Drawing.
    strokes = [([(50, 50), (100, 100), (150, 60)], (1, 0, 0), 3.0, 1.0)]
    model.add_drawing(0, strokes)

    # Compress produces a valid, non-empty PDF.
    data = model.make_compressed_bytes(quality=40)
    comp = _fitz.open("pdf", data)
    assert comp.page_count == model.page_count, "compressed page count mismatch"
    comp.close()

    # Single-page compress preview (fast JPEG path).
    jpg = model.compressed_page_jpeg(0, 40)
    assert jpg[:2] == b"\xff\xd8", "compressed_page_jpeg did not return JPEG data"
    print("[ok] page revert / origin tracking / drawing / compress")


def test_editable_objects(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    import fitz as _fitz

    sample = os.path.join(tmp, "objects_sample.pdf")
    make_sample_pdf(sample, 1)
    png = os.path.join(tmp, "obj.png")
    make_sample_png(png)

    model = PdfDocumentModel(path=sample)
    model.add_shape(0, "rect", _fitz.Rect(50, 50, 200, 150), color=(1, 0, 0), width=2)
    model.add_shape(0, "ellipse", _fitz.Rect(60, 200, 220, 300), color=(0, 0, 1))
    model.add_drawing(0, [([(30, 400), (60, 420), (90, 405)], (0, 0.5, 0), 3, 1.0)])
    model.add_image_overlay(0, png, _fitz.Rect(300, 300, 420, 420))

    objs = model.list_page_objects(0)
    kinds = [o["kind"] for o in objs]
    assert kinds.count("shape") == 3, f"expected 3 shapes/drawings, got {kinds}"
    assert "image" in kinds, "overlay image not listed as an object"

    # Move a shape, restyle it, then delete the image.
    shape = next(o for o in objs if o["kind"] == "shape")
    model.move_object(0, shape, 15, 15)
    model.restyle_shape(0, shape["xref"], color=(0, 0, 0))

    img = next(o for o in objs if o["kind"] == "image")
    before = len(model.list_page_objects(0))
    model.delete_object(0, img)
    after = model.list_page_objects(0)
    assert not any(o["kind"] == "image" for o in after), "image not deleted"
    assert len(after) < before, "object count did not shrink after delete"
    print("[ok] editable objects (shapes / drawings / images: list / move / restyle / delete)")


def test_ink_roundtrip_and_image_text(tmp: str) -> None:
    from pdf_editor.core.pdf_model import PdfDocumentModel
    import fitz as _fitz

    # Ink strokes can be read back and replaced (so earlier strokes are editable).
    sample = os.path.join(tmp, "ink_sample.pdf")
    make_sample_pdf(sample, 1)
    model = PdfDocumentModel(path=sample)
    model.add_drawing(0, [([(30, 30), (60, 60), (90, 45)], (1, 0, 0), 3, 1.0)])
    strokes = model.get_ink_strokes(0)
    assert len(strokes) == 1, f"expected 1 stroke read back, got {len(strokes)}"
    # Replace with two strokes (simulating edit + add).
    strokes.append(([(100, 100), (140, 130)], (0, 0, 1), 2, 1.0))
    model.set_ink_strokes(0, strokes)
    assert len(model.get_ink_strokes(0)) == 2, "set_ink_strokes did not replace correctly"

    # Deleting an image must NOT remove text sitting behind it.
    sample2 = os.path.join(tmp, "imgtext_sample.pdf")
    doc = _fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((90, 360), "KEEP THIS TEXT", fontsize=20)
    doc.save(sample2)
    doc.close()
    png = os.path.join(tmp, "cover.png")
    make_sample_png(png)
    model2 = PdfDocumentModel(path=sample2)
    model2.add_image_overlay(0, png, _fitz.Rect(80, 330, 320, 420))
    img = next(o for o in model2.list_page_objects(0) if o["kind"] == "image")
    model2.delete_object(0, img)
    assert "KEEP THIS TEXT" in model2.page(0).get_text(), "text behind image was wrongly removed"
    assert not any(o["kind"] == "image" for o in model2.list_page_objects(0)), "image not removed"
    print("[ok] ink stroke read/replace + image delete preserves text behind")


def test_same_file_independence(tmp: str) -> None:
    """Opening the same file twice and saving one must not blank the other."""
    from pdf_editor.core.pdf_model import PdfDocumentModel

    sample = os.path.join(tmp, "shared.pdf")
    make_sample_pdf(sample, 3)

    a = PdfDocumentModel(path=sample)
    b = PdfDocumentModel(path=sample)
    assert a.page_count == 3 and b.page_count == 3

    # Edit and save copy A to a new file.
    a.delete_pages([0])
    out_a = os.path.join(tmp, "shared_editedA.pdf")
    a.save_plain(out_a)

    # B must still be intact and readable (not blanked by A's save).
    assert b.page_count == 3, "second copy lost pages after saving the first"
    assert "Page 1" in b.page(0).get_text(), "second copy went blank after saving the first"

    # The original file on disk must be unchanged.
    orig = PdfDocumentModel(path=sample)
    assert orig.page_count == 3, "original file was modified"
    print("[ok] same-file opened twice stays independent; original untouched")


def test_encryption(tmp: str) -> str:
    from pdf_editor.core import security

    sample = os.path.join(tmp, "sample.pdf")
    with open(sample, "rb") as handle:
        data = handle.read()
    locked = os.path.join(tmp, "locked.pdf")
    security.save_encrypted(data, locked, user_password="1234")

    probe = security.probe_encryption(locked)
    assert probe["needs_password"], "encrypted file should need a password"

    doc = fitz.open(locked)
    assert doc.needs_pass, "fitz should report needs_pass"
    assert doc.authenticate("1234"), "correct password should authenticate"
    doc.close()
    print("[ok] encryption save + detection + authenticate")
    return locked


def test_recovery_engine(locked: str) -> None:
    from pdf_editor.core import password_recovery as pr

    # Direct worker function check.
    pr._init_worker(locked)
    assert pr._try_batch(["0000", "9999"])[:2] == (None, 2), "false positives in _try_batch"
    found, _, _ = pr._try_batch(["1233", "1234", "1235"])
    assert found == "1234", "worker did not find known password"

    # Config-driven generator + estimate.
    cfg = {"mode": "charset", "charset": pr.CHARSETS["digits"], "min_len": 4,
           "max_len": 4, "try_common": False}
    assert pr.estimate_total(cfg) == 10000, "numeric 4-digit estimate wrong"
    first = next(iter(pr.build_generator(cfg)))
    assert first == "0000", "generator start wrong"
    print("[ok] recovery engine (worker + generators + estimate)")


def test_recovery_multiprocess(locked: str) -> None:
    """Exercise the real ProcessPoolExecutor path used by the controller."""
    from pdf_editor.core import password_recovery as pr

    cfg = {"mode": "charset", "charset": pr.CHARSETS["digits"], "min_len": 4,
           "max_len": 4, "try_common": False}
    batches = pr.chunked(pr.build_generator(cfg), 500)
    found = None
    with ProcessPoolExecutor(max_workers=2, initializer=pr._init_worker,
                             initargs=(locked,)) as ex:
        inflight = {ex.submit(pr._try_batch, b) for b in
                    [next(batches), next(batches)]}
        while inflight and found is None:
            done, inflight = wait(inflight, timeout=5, return_when=FIRST_COMPLETED)
            for fut in done:
                pw, _, _ = fut.result()
                if pw:
                    found = pw
                    break
            for b in batches:
                inflight.add(ex.submit(pr._try_batch, b))
                if len(inflight) >= 4:
                    break
    assert found == "1234", f"multi-process crack failed (got {found})"
    print("[ok] multi-process password recovery cracked '1234'")


def test_gui_construction(tmp: str) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from pdf_editor.main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow()
    window.show()
    session = window.current_session()
    session.open_files([os.path.join(tmp, "sample.pdf")])
    app.processEvents()
    # A second session (multi-session support).
    window.new_session()
    app.processEvents()
    assert window.tabs.count() == 2, "expected two session tabs"
    window.close()
    print("[ok] GUI constructs headlessly (sessions/tabs/open)")


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        make_sample_pdf(os.path.join(tmp, "sample.pdf"), 5)
        test_core(tmp)
        test_images_and_crop(tmp)
        test_undo_redo_revert(tmp)
        test_editable_text(tmp)
        test_page_revert_and_compress(tmp)
        test_editable_objects(tmp)
        test_ink_roundtrip_and_image_text(tmp)
        test_same_file_independence(tmp)
        locked = test_encryption(tmp)
        test_recovery_engine(locked)
        test_recovery_multiprocess(locked)
        test_gui_construction(tmp)
    print("\nAll smoke tests passed.")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
