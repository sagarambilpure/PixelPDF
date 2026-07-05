"""Wrapper around a single PyMuPDF document, exposing page-level edit operations.

The in-memory ``fitz.Document`` is treated as the single source of truth for
page order and rotation; UI widgets mirror it.
"""
from __future__ import annotations

import io
import itertools
import os
from typing import Iterable, List, Optional, Sequence

import fitz


class PdfDocumentModel:
    _id_counter = itertools.count(1)

    def __init__(self, path: Optional[str] = None, doc: Optional["fitz.Document"] = None,
                 name: Optional[str] = None):
        self.uid = next(self._id_counter)
        self.path: Optional[str] = path
        # The original file this document was opened from. It is never
        # overwritten by the app \u2014 edits are always saved to a new file.
        self.source_path: Optional[str] = path
        if doc is not None:
            self.doc = doc
        elif path is not None:
            # Read the file fully into memory and open from that copy, so this
            # model never keeps a lazy handle to the file on disk. This makes
            # every open document independent of the source file *and* of any
            # other model opened from the same path (fixes the "other copy goes
            # blank after saving" bug and lets the same file be added twice).
            with open(path, "rb") as handle:
                data = handle.read()
            self.doc = fitz.open("pdf", data)
        else:
            self.doc = fitz.open()  # empty in-memory PDF

        self.name = name or (os.path.basename(path) if path else "Untitled.pdf")
        # Encryption state.
        self.needs_password = bool(self.doc.needs_pass)
        self.is_encrypted = bool(self.doc.is_encrypted)
        self.unlocked = not self.needs_password
        self.password: Optional[str] = "" if self.unlocked else None
        self.modified = False

        # Undo / redo / revert support (byte snapshots of the whole document).
        self._undo_stack: List[bytes] = []
        self._redo_stack: List[bytes] = []
        self._max_undo = 40
        self._original_bytes: Optional[bytes] = None
        self._original_doc: Optional["fitz.Document"] = None
        # Maps current page index -> original page index (or None if the page
        # was added after opening). Lets us revert a single page.
        self._origin_ids: List[Optional[int]] = []
        if self.unlocked:
            self._capture_original()

    # ------------------------------------------------------------------ #
    # Undo / redo / revert
    # ------------------------------------------------------------------ #
    def _capture_original(self) -> None:
        """Remember the pristine state so the user can revert later."""
        if self._original_bytes is None:
            try:
                self._original_bytes = self.doc.tobytes(garbage=3, deflate=True)
                self._origin_ids = list(range(self.doc.page_count))
            except Exception:
                self._original_bytes = None

    def _origin_doc(self) -> Optional["fitz.Document"]:
        if self._original_doc is None and self._original_bytes is not None:
            try:
                self._original_doc = fitz.open("pdf", self._original_bytes)
            except Exception:
                self._original_doc = None
        return self._original_doc

    def can_revert_page(self, index: int) -> bool:
        return (0 <= index < len(self._origin_ids)
                and self._origin_ids[index] is not None
                and self._original_bytes is not None)

    def revert_page(self, index: int) -> bool:
        """Restore a single page to how it was when the PDF was opened."""
        if not self.can_revert_page(index):
            return False
        origin = self._origin_doc()
        if origin is None:
            return False
        oid = self._origin_ids[index]
        self._snapshot()
        try:
            self.doc.delete_page(index)
            self.doc.insert_pdf(origin, from_page=oid, to_page=oid, start_at=index)
        except Exception:
            return False
        self.modified = True
        return True

    def _snapshot(self) -> None:
        """Push the current document state onto the undo stack.

        Call this at the very start of any mutating operation.
        """
        if not self.unlocked:
            return
        try:
            data = self.doc.tobytes(garbage=3, deflate=True)
        except Exception:
            return
        self._undo_stack.append((data, list(self._origin_ids)))
        if len(self._undo_stack) > self._max_undo:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _reopen(self, data: bytes) -> None:
        old = self.doc
        self.doc = fitz.open("pdf", data)
        try:
            old.close()
        except Exception:
            pass
        self.unlocked = True
        self.needs_password = False

    def _compact(self) -> None:
        """Rewrite the document to a clean state (stable annotation/xref table)."""
        try:
            data = self.doc.tobytes(garbage=3, deflate=True)
        except Exception:
            return
        self._reopen(data)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def undo(self) -> bool:
        if not self._undo_stack:
            return False
        try:
            current = self.doc.tobytes(garbage=3, deflate=True)
        except Exception:
            current = None
        data, origins = self._undo_stack.pop()
        if current is not None:
            self._redo_stack.append((current, list(self._origin_ids)))
        self._reopen(data)
        self._origin_ids = list(origins)
        self.modified = True
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            return False
        try:
            current = self.doc.tobytes(garbage=3, deflate=True)
        except Exception:
            current = None
        data, origins = self._redo_stack.pop()
        if current is not None:
            self._undo_stack.append((current, list(self._origin_ids)))
        self._reopen(data)
        self._origin_ids = list(origins)
        self.modified = True
        return True

    def revert_to_original(self) -> bool:
        if self._original_bytes is None:
            return False
        self._snapshot()  # so revert itself can be undone
        self._reopen(self._original_bytes)
        self._origin_ids = list(range(self.doc.page_count))
        self.modified = True
        return True

    # ------------------------------------------------------------------ #
    # Encryption / unlocking
    # ------------------------------------------------------------------ #
    def authenticate(self, password: str) -> bool:
        """Try to unlock the document with ``password``. Returns success."""
        try:
            result = self.doc.authenticate(password)
        except Exception:
            return False
        if result:
            self.unlocked = True
            self.needs_password = False
            self.password = password
            self._capture_original()
            return True
        return False

    # ------------------------------------------------------------------ #
    # Basic info
    # ------------------------------------------------------------------ #
    @property
    def page_count(self) -> int:
        if not self.unlocked:
            return 0
        try:
            return self.doc.page_count
        except Exception:
            return 0

    def page(self, index: int) -> "fitz.Page":
        return self.doc[index]

    def page_rotation(self, index: int) -> int:
        try:
            return self.doc[index].rotation
        except Exception:
            return 0

    # ------------------------------------------------------------------ #
    # Structural edits
    # ------------------------------------------------------------------ #
    def _origin_or_pad(self) -> List[Optional[int]]:
        """Return ``_origin_ids`` padded/truncated to the current page count."""
        n = self.doc.page_count
        ids = list(self._origin_ids)
        if len(ids) < n:
            ids += [None] * (n - len(ids))
        elif len(ids) > n:
            ids = ids[:n]
        return ids

    def reorder(self, new_order: Sequence[int]) -> None:
        """Rearrange pages so they follow ``new_order`` (a permutation of indices)."""
        self._snapshot()
        ids = self._origin_or_pad()
        self.doc.select(list(new_order))
        self._origin_ids = [ids[i] if 0 <= i < len(ids) else None for i in new_order]
        self.modified = True

    def delete_pages(self, indices: Iterable[int]) -> None:
        remove = set(indices)
        keep = [i for i in range(self.page_count) if i not in remove]
        if not keep:
            raise ValueError("Cannot delete every page.")
        self._snapshot()
        ids = self._origin_or_pad()
        self.doc.select(keep)
        self._origin_ids = [ids[i] for i in keep]
        self.modified = True

    def duplicate_pages(self, indices: Iterable[int]) -> None:
        """Duplicate each given page, inserting the copy right after the original."""
        dupe = set(indices)
        order: List[int] = []
        for i in range(self.page_count):
            order.append(i)
            if i in dupe:
                order.append(i)
        self._snapshot()
        ids = self._origin_or_pad()
        self.doc.select(order)
        self._origin_ids = [ids[i] for i in order]
        self.modified = True

    def rotate_pages(self, indices: Iterable[int], delta: int) -> None:
        self._snapshot()
        for i in indices:
            page = self.doc[i]
            page.set_rotation((page.rotation + delta) % 360)
        self.modified = True

    def rotate_all(self, delta: int) -> None:
        self.rotate_pages(range(self.page_count), delta)

    def insert_blank_page(self, at: int, width: float = 595, height: float = 842) -> None:
        """Insert a blank page (default A4 portrait) at position ``at``."""
        at = max(0, min(at, self.page_count))
        self._snapshot()
        self.doc.new_page(pno=at, width=width, height=height)
        ids = self._origin_or_pad()
        ids.insert(at, None)
        self._origin_ids = ids
        self.modified = True

    def move_page(self, src: int, dst: int) -> None:
        self._snapshot()
        self.doc.move_page(src, dst)
        self.modified = True

    def import_pages(self, other: "PdfDocumentModel", at: Optional[int] = None) -> None:
        """Insert all pages of ``other`` at position ``at`` (default: append)."""
        if at is None:
            at = self.page_count
        self._snapshot()
        added = other.doc.page_count
        self.doc.insert_pdf(other.doc, start_at=at)
        ids = self._origin_or_pad()
        for k in range(added):
            ids.insert(at + k, None)
        self._origin_ids = ids
        self.modified = True

    # ------------------------------------------------------------------ #
    # Extraction / export helpers
    # ------------------------------------------------------------------ #
    def extract_to_doc(self, indices: Sequence[int]) -> "fitz.Document":
        """Return a new (in-memory) fitz doc containing only ``indices`` in order."""
        new = fitz.open()
        for i in indices:
            new.insert_pdf(self.doc, from_page=i, to_page=i)
        return new

    def export_page_image(self, index: int, out_path: str, dpi: int = 200) -> None:
        zoom = dpi / 72.0
        pix = self.doc[index].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        pix.save(out_path)

    # ------------------------------------------------------------------ #
    # Watermark / stamp
    # ------------------------------------------------------------------ #
    def add_text_watermark(self, indices: Iterable[int], text: str, fontsize: int = 48,
                           color=(0.6, 0.6, 0.6), opacity: float = 0.3,
                           angle: float = 45.0) -> None:
        self._snapshot()
        for i in indices:
            page = self.doc[i]
            rect = page.rect
            pivot = fitz.Point(rect.width / 2, rect.height / 2)
            mat = fitz.Matrix(angle)
            try:
                text_len = fitz.get_text_length(text, fontname="helv", fontsize=fontsize)
            except Exception:
                text_len = fontsize * len(text) * 0.5
            start = fitz.Point(rect.width / 2 - text_len / 2, rect.height / 2)
            writer = fitz.TextWriter(rect, opacity=opacity, color=color)
            writer.append(start, text, fontsize=fontsize)
            writer.write_text(page, morph=(pivot, mat))
        self.modified = True

    # ------------------------------------------------------------------ #
    # Images, signatures, text overlays & cropping
    # ------------------------------------------------------------------ #
    @staticmethod
    def _to_unrotated_rect(page: "fitz.Page", disp_rect: "fitz.Rect") -> "fitz.Rect":
        """Convert a rect expressed in the *rendered* (rotated) page space into
        the page's unrotated coordinate space used by insert_image/insert_text."""
        try:
            return disp_rect * page.derotation_matrix
        except Exception:
            return disp_rect

    def add_image_overlay(self, index: int, image_path: str, disp_rect: "fitz.Rect",
                          keep_proportion: bool = True, opacity: float = 1.0) -> None:
        """Stamp an image (e.g. a signature PNG) onto page ``index``.

        ``disp_rect`` is given in the rendered page space (top-left origin,
        same as what the placement editor shows the user).
        """
        page = self.doc[index]
        rect = self._to_unrotated_rect(page, disp_rect)
        self._snapshot()
        kwargs = dict(filename=image_path, keep_proportion=keep_proportion,
                      overlay=True, rotate=page.rotation)
        if opacity is not None and opacity < 1.0:
            kwargs["alpha"] = int(max(0.0, min(1.0, opacity)) * 255)
        try:
            page.insert_image(rect, **kwargs)
        except TypeError:
            kwargs.pop("alpha", None)
            page.insert_image(rect, **kwargs)
        self.modified = True

    # --- Re-editable text (stored as FreeText annotations) ------------- #
    _FONT_MAP = {
        "Helvetica": "helv", "Helvetica Bold": "hebo", "Times": "tiro",
        "Times Bold": "tibo", "Courier": "cour", "Courier Bold": "cobo",
    }

    def add_text_annot(self, index: int, disp_rect: "fitz.Rect", text: str,
                       fontsize: int = 18, color=(0, 0, 0),
                       font: str = "Helvetica") -> None:
        """Add re-editable text as a FreeText annotation on page ``index``."""
        page = self.doc[index]
        rect = self._to_unrotated_rect(page, disp_rect)
        self._snapshot()
        fontname = self._FONT_MAP.get(font, "helv")
        annot = page.add_freetext_annot(
            rect, text, fontsize=fontsize, fontname=fontname,
            text_color=color, border_color=None, fill_color=None)
        # Stash editable metadata so we can round-trip it later.
        meta = f"{font}|{fontsize}|{color[0]:.3f},{color[1]:.3f},{color[2]:.3f}"
        try:
            annot.set_info(title="pixelpdf-text", subject=meta)
        except Exception:
            pass
        annot.update()
        self.modified = True

    def add_text_overlay(self, index: int, text: str, disp_point,
                         fontsize: int = 18, color=(0, 0, 0),
                         fontname: str = "helv") -> None:
        """Backwards-compatible: place text near ``disp_point`` as an annotation."""
        x, y = disp_point[0], disp_point[1]
        w = max(60, int(fontsize * 0.6 * max(1, len(text))))
        h = int(fontsize * 1.8)
        import fitz as _f
        self.add_text_annot(index, _f.Rect(x, y - fontsize, x + w, y + h), text,
                            fontsize=fontsize, color=color)

    def list_text_annots(self, index: int):
        """Return a list of dicts describing editable text on page ``index``."""
        page = self.doc[index]
        items = []
        try:
            annots = list(page.annots(types=[fitz.PDF_ANNOT_FREE_TEXT]))
        except Exception:
            annots = [a for a in page.annots() if a.type[0] == fitz.PDF_ANNOT_FREE_TEXT] \
                if page.annots() else []
        for annot in annots:
            info = annot.info
            content = info.get("content", "")
            font, size, color = "Helvetica", 18, (0, 0, 0)
            meta = info.get("subject", "")
            if meta and "|" in meta:
                try:
                    f, s, c = meta.split("|")
                    font = f
                    size = int(float(s))
                    color = tuple(float(v) for v in c.split(","))
                except Exception:
                    pass
            r = annot.rect
            items.append({
                "xref": annot.xref, "text": content, "font": font,
                "fontsize": size, "color": color, "rect": (r.x0, r.y0, r.x1, r.y1),
            })
        return items

    def update_text_annot(self, index: int, xref: int, text: str,
                          fontsize: int, color, font: str) -> None:
        """Replace the FreeText annotation ``xref`` with new content/style."""
        page = self.doc[index]
        self._snapshot()
        target = None
        for annot in page.annots(types=[fitz.PDF_ANNOT_FREE_TEXT]):
            if annot.xref == xref:
                target = annot
                break
        if target is None:
            return
        rect = target.rect
        page.delete_annot(target)
        fontname = self._FONT_MAP.get(font, "helv")
        annot = page.add_freetext_annot(
            rect, text, fontsize=fontsize, fontname=fontname, text_color=color)
        meta = f"{font}|{fontsize}|{color[0]:.3f},{color[1]:.3f},{color[2]:.3f}"
        try:
            annot.set_info(title="pixelpdf-text", subject=meta)
        except Exception:
            pass
        annot.update()
        self._compact()
        self.modified = True

    def delete_text_annot(self, index: int, xref: int) -> None:
        page = self.doc[index]
        self._snapshot()
        for annot in page.annots(types=[fitz.PDF_ANNOT_FREE_TEXT]):
            if annot.xref == xref:
                page.delete_annot(annot)
                break
        self._compact()
        self.modified = True

    def add_shape(self, index: int, shape_type: str, disp_rect: "fitz.Rect",
                  color=(0, 0, 0), fill=None, width: float = 1.5,
                  opacity: float = 1.0) -> None:
        """Add a shape as an editable annotation on page ``index``.

        shape_type = 'rect' | 'ellipse' | 'line'.  ``disp_rect`` is in rendered
        page space; for 'line' the diagonal of the rect is used. Stored as a
        native annotation so it can later be moved, restyled or deleted.
        """
        page = self.doc[index]
        rect = self._to_unrotated_rect(page, disp_rect)
        self._snapshot()
        if shape_type == "ellipse":
            annot = page.add_circle_annot(rect)
        elif shape_type == "line":
            annot = page.add_line_annot(fitz.Point(rect.x0, rect.y0),
                                        fitz.Point(rect.x1, rect.y1))
        else:  # rect
            annot = page.add_rect_annot(rect)
        annot.set_colors(stroke=color, fill=fill)
        annot.set_border(width=max(0.5, width))
        annot.set_opacity(opacity)
        meta = f"{shape_type}|{width}"
        try:
            annot.set_info(title="pixelpdf-shape", subject=meta)
        except Exception:
            pass
        annot.update()
        self.modified = True

    def add_drawing(self, index: int, strokes, snapshot: bool = True) -> None:
        """Add freehand strokes as editable ink annotations on page ``index``.

        ``strokes`` is a list of ``(points, color, width, opacity)`` where
        ``points`` are (x, y) pairs in the page's rendered coordinate space.
        """
        page = self.doc[index]
        if snapshot:
            self._snapshot()
        derot = page.derotation_matrix
        for points, color, width, opacity in strokes:
            if len(points) < 2:
                continue
            fpts = []
            for x, y in points:
                p = fitz.Point(x, y) * derot
                fpts.append((p.x, p.y))
            annot = page.add_ink_annot([fpts])
            annot.set_colors(stroke=color)
            annot.set_border(width=max(0.5, width))
            annot.set_opacity(opacity)
            try:
                annot.set_info(title="pixelpdf-draw", subject="ink")
            except Exception:
                pass
            annot.update()
        self.modified = True

    # ------------------------------------------------------------------ #
    # Editable objects manager (text / shapes / drawings / images)
    # ------------------------------------------------------------------ #
    def get_ink_strokes(self, index: int):
        """Return existing freehand strokes on the page in rendered coords.

        Each item is ``(points, color, width, opacity)`` matching the format the
        drawing editor uses, so previously drawn strokes can be re-edited/erased.
        """
        page = self.doc[index]
        rot = page.rotation_matrix
        strokes = []
        try:
            annots = list(page.annots(types=[fitz.PDF_ANNOT_INK]))
        except Exception:
            annots = []
        for annot in annots:
            colors = annot.colors or {}
            stroke_col = colors.get("stroke") or [0, 0, 0]
            width = (annot.border or {}).get("width", 1.5) or 1.5
            opacity = annot.opacity if annot.opacity and annot.opacity > 0 else 1.0
            for path in (annot.vertices or []):
                pts = []
                for x, y in path:
                    p = fitz.Point(x, y) * rot  # unrotated -> rendered space
                    pts.append((p.x, p.y))
                if len(pts) >= 2:
                    strokes.append((pts, tuple(stroke_col), float(width), float(opacity)))
        return strokes

    def clear_ink(self, index: int) -> None:
        """Remove all freehand ink strokes from the page (no snapshot)."""
        page = self.doc[index]
        try:
            annots = list(page.annots(types=[fitz.PDF_ANNOT_INK]))
        except Exception:
            annots = []
        for annot in annots:
            page.delete_annot(annot)

    def set_ink_strokes(self, index: int, strokes) -> None:
        """Replace all freehand strokes on the page with ``strokes``."""
        self._snapshot()
        self.clear_ink(index)
        self.add_drawing(index, strokes, snapshot=False)
        self.modified = True

    _SHAPE_TYPE_NAMES = {
        fitz.PDF_ANNOT_SQUARE: "Rectangle",
        fitz.PDF_ANNOT_CIRCLE: "Ellipse",
        fitz.PDF_ANNOT_LINE: "Line",
        fitz.PDF_ANNOT_INK: "Drawing",
        fitz.PDF_ANNOT_POLY_LINE: "Drawing",
    }

    def list_page_objects(self, index: int):
        """Return a list of editable objects on the page (text, shapes, images)."""
        page = self.doc[index]
        items = []
        try:
            annots = list(page.annots())
        except Exception:
            annots = []
        for annot in annots:
            atype = annot.type[0]
            info = annot.info
            r = annot.rect
            rect = (r.x0, r.y0, r.x1, r.y1)
            if atype == fitz.PDF_ANNOT_FREE_TEXT:
                items.append({"kind": "text", "xref": annot.xref,
                              "label": f"Text: {info.get('content', '')[:30]}",
                              "rect": rect})
            elif atype in self._SHAPE_TYPE_NAMES:
                name = self._SHAPE_TYPE_NAMES[atype]
                items.append({"kind": "shape", "xref": annot.xref,
                              "label": f"{name}", "rect": rect,
                              "atype": atype})
        # Raster images embedded on the page.
        try:
            seen_img = set()
            for info in page.get_image_info(xrefs=True):
                bbox = info.get("bbox")
                xref = info.get("xref", 0)
                # Dedupe by xref so one image is a single entry.
                if not bbox or not xref or xref in seen_img:
                    continue
                seen_img.add(xref)
                items.append({"kind": "image", "xref": xref,
                              "label": "Image", "rect": tuple(bbox)})
        except Exception:
            pass
        return items

    def delete_object(self, index: int, obj: dict) -> None:
        page = self.doc[index]
        self._snapshot()
        if obj["kind"] == "image":
            # Redact only the image in its bbox while preserving text and line
            # art behind it (uses the text-NONE / image-REMOVE options).
            page.add_redact_annot(fitz.Rect(obj["rect"]))
            try:
                page.apply_redactions(
                    text=fitz.PDF_REDACT_TEXT_NONE,
                    images=fitz.PDF_REDACT_IMAGE_REMOVE,
                    graphics=fitz.PDF_REDACT_LINE_ART_NONE)
            except TypeError:
                page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_REMOVE)
        else:
            for annot in page.annots():
                if annot.xref == obj["xref"]:
                    page.delete_annot(annot)
                    break
        self._compact()
        self.modified = True

    def move_object(self, index: int, obj: dict, dx: float, dy: float) -> None:
        """Move an annotation object by (dx, dy) in rendered page points."""
        page = self.doc[index]
        if obj["kind"] == "image":
            return  # images are moved via replace; skip for now
        self._snapshot()
        for annot in page.annots():
            if annot.xref == obj["xref"]:
                r = annot.rect
                annot.set_rect(fitz.Rect(r.x0 + dx, r.y0 + dy, r.x1 + dx, r.y1 + dy))
                annot.update()
                break
        self.modified = True

    def restyle_shape(self, index: int, xref: int, color=None, fill=None,
                      width: Optional[float] = None, opacity: Optional[float] = None) -> None:
        page = self.doc[index]
        self._snapshot()
        for annot in page.annots():
            if annot.xref == xref:
                if color is not None or fill is not None:
                    annot.set_colors(stroke=color, fill=fill)
                if width is not None:
                    annot.set_border(width=max(0.5, width))
                if opacity is not None:
                    annot.set_opacity(opacity)
                annot.update()
                break
        self.modified = True

    def replace_image_object(self, index: int, xref: int, new_image_path: str) -> None:
        page = self.doc[index]
        self._snapshot()
        try:
            page.replace_image(xref, filename=new_image_path)
        except Exception:
            pass
        self._compact()
        self.modified = True

    def crop_page(self, index: int, disp_rect: "fitz.Rect", snapshot: bool = True) -> None:
        """Crop page ``index`` to ``disp_rect`` (given in rendered page space)."""
        page = self.doc[index]
        rect = self._to_unrotated_rect(page, disp_rect)
        rect = rect & page.mediabox  # clamp inside the media box
        if rect.is_empty or rect.width < 2 or rect.height < 2:
            raise ValueError("Crop area is too small.")
        if snapshot:
            self._snapshot()
        page.set_cropbox(rect)
        self.modified = True

    def crop_all_pages(self, disp_rect: "fitz.Rect") -> None:
        """Crop every page to ``disp_rect`` with a single undo snapshot."""
        self._snapshot()
        for i in range(self.page_count):
            try:
                self.crop_page(i, disp_rect, snapshot=False)
            except ValueError:
                continue

    def crop_pages_margins(self, indices: Iterable[int], left: float, top: float,
                           right: float, bottom: float) -> None:
        """Crop pages by trimming margins (in points) from each side."""
        for i in indices:
            page = self.doc[i]
            r = page.rect
            new = fitz.Rect(r.x0 + left, r.y0 + top, r.x1 - right, r.y1 - bottom)
            new = self._to_unrotated_rect(page, new) & page.mediabox
            if not new.is_empty and new.width > 2 and new.height > 2:
                page.set_cropbox(new)
        self.modified = True

    def _image_to_pdf_bytes(self, image_path: str) -> bytes:
        """Wrap a raster image into a single-page PDF sized to the image."""
        img = fitz.open(image_path)
        try:
            pdf_bytes = img.convert_to_pdf()
        finally:
            img.close()
        return pdf_bytes

    def insert_image_as_page(self, image_path: str, at: Optional[int] = None,
                             snapshot: bool = True) -> None:
        """Insert a raster image as a brand-new page at position ``at`` (default end)."""
        if at is None:
            at = self.page_count
        if snapshot:
            self._snapshot()
        pdf_bytes = self._image_to_pdf_bytes(image_path)
        img_pdf = fitz.open("pdf", pdf_bytes)
        try:
            self.doc.insert_pdf(img_pdf, start_at=at)
        finally:
            img_pdf.close()
        ids = self._origin_or_pad()
        ids.insert(min(at, len(ids)), None)
        self._origin_ids = ids
        self.modified = True

    # ------------------------------------------------------------------ #
    # Compression
    # ------------------------------------------------------------------ #
    def make_compressed_bytes(self, quality: int, dpi: Optional[int] = None) -> bytes:
        """Return a compressed copy of the document as bytes.

        ``quality`` is 1..100 (JPEG quality). Pages are rasterised at ``dpi``
        (derived from quality when not given) which shrinks image-heavy PDFs a
        lot and gives a predictable, previewable result.
        """
        quality = max(5, min(100, int(quality)))
        if dpi is None:
            # Map quality 5..100 -> dpi 50..200.
            dpi = int(50 + (quality / 100.0) * 150)
        zoom = dpi / 72.0
        matrix = fitz.Matrix(zoom, zoom)
        out = fitz.open()
        for page in self.doc:
            rect = page.rect
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            try:
                img = pix.tobytes(output="jpg", jpg_quality=quality)
            except TypeError:
                img = pix.tobytes("jpg")
            new_page = out.new_page(width=rect.width, height=rect.height)
            new_page.insert_image(new_page.rect, stream=img)
        data = out.tobytes(garbage=4, deflate=True)
        out.close()
        return data

    def compressed_page_jpeg(self, index: int, quality: int,
                             dpi: Optional[int] = None) -> bytes:
        """Return the JPEG bytes of a single page at the given compression
        quality \u2014 fast, for previewing what compression will look like."""
        quality = max(5, min(100, int(quality)))
        if dpi is None:
            dpi = int(50 + (quality / 100.0) * 150)
        zoom = dpi / 72.0
        pix = self.doc[index].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        try:
            return pix.tobytes(output="jpg", jpg_quality=quality)
        except TypeError:
            return pix.tobytes("jpg")

    # ------------------------------------------------------------------ #
    # Serialisation
    # ------------------------------------------------------------------ #
    def to_bytes(self) -> bytes:
        return self.doc.tobytes(garbage=3, deflate=True)

    def save_plain(self, path: str) -> None:
        """Save without encryption (removes any password if authenticated)."""
        incremental = bool(self.path) and os.path.abspath(path) == os.path.abspath(self.path)
        if incremental:
            # Cannot incrementally save when structure changed / encryption differs;
            # write to bytes then replace to be safe.
            data = self.to_bytes()
            with open(path, "wb") as handle:
                handle.write(data)
        else:
            self.doc.save(path, garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_NONE)
        self.modified = False
        self.path = path
        self.name = os.path.basename(path)

    def close(self) -> None:
        try:
            self.doc.close()
        except Exception:
            pass
        if self._original_doc is not None:
            try:
                self._original_doc.close()
            except Exception:
                pass
