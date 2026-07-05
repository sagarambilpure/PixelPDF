"""A session holds an ordered list of open PDFs and cross-document operations
(merge, split, reorder)."""
from __future__ import annotations

import itertools
import os
from typing import List, Optional, Sequence

import fitz

from pdf_editor.core.pdf_model import PdfDocumentModel


class Session:
    _counter = itertools.count(1)

    def __init__(self, title: Optional[str] = None):
        self.number = next(self._counter)
        self.title = title or f"Session {self.number}"
        self.documents: List[PdfDocumentModel] = []

    # ------------------------------------------------------------------ #
    def add_document(self, path: str) -> PdfDocumentModel:
        model = PdfDocumentModel(path=path)
        self.documents.append(model)
        return model

    def add_model(self, model: PdfDocumentModel) -> None:
        self.documents.append(model)

    def remove_document(self, model: PdfDocumentModel) -> None:
        if model in self.documents:
            self.documents.remove(model)
            model.close()

    def index_of(self, model: PdfDocumentModel) -> int:
        return self.documents.index(model)

    def find_by_uid(self, uid: int) -> Optional[PdfDocumentModel]:
        for doc in self.documents:
            if doc.uid == uid:
                return doc
        return None

    def reorder(self, uid_order: Sequence[int]) -> None:
        """Reorder ``documents`` to match a sequence of uids."""
        lookup = {d.uid: d for d in self.documents}
        self.documents = [lookup[u] for u in uid_order if u in lookup]

    # ------------------------------------------------------------------ #
    def merge(self, models: Optional[Sequence[PdfDocumentModel]] = None,
              name: str = "Merged.pdf") -> PdfDocumentModel:
        """Merge the given documents (default: all, in current order) into a new PDF."""
        sources = list(models) if models is not None else list(self.documents)
        locked = [m.name for m in sources if not m.unlocked]
        if locked:
            raise PermissionError(
                "These documents are locked and must be unlocked first:\n  "
                + "\n  ".join(locked)
            )
        merged = fitz.open()
        for model in sources:
            merged.insert_pdf(model.doc)
        return PdfDocumentModel(doc=merged, name=name)

    def split_ranges(self, model: PdfDocumentModel, out_dir: str,
                     mode: str = "each", size: int = 1,
                     ranges: Optional[Sequence[tuple]] = None) -> List[str]:
        """Split ``model`` into multiple files. Returns list of written paths.

        mode = 'each'   -> one file per page
        mode = 'chunks' -> one file every ``size`` pages
        mode = 'ranges' -> use explicit (start, end) 1-based inclusive ranges
        """
        base = os.path.splitext(model.name)[0]
        os.makedirs(out_dir, exist_ok=True)
        written: List[str] = []
        n = model.page_count

        if mode == "each":
            groups = [(i, i) for i in range(n)]
        elif mode == "chunks":
            size = max(1, size)
            groups = [(i, min(i + size - 1, n - 1)) for i in range(0, n, size)]
        else:  # ranges (1-based inclusive)
            groups = []
            for start, end in (ranges or []):
                groups.append((max(0, start - 1), min(n - 1, end - 1)))

        for idx, (start, end) in enumerate(groups, start=1):
            if start > end:
                continue
            part = fitz.open()
            part.insert_pdf(model.doc, from_page=start, to_page=end)
            out_path = os.path.join(out_dir, f"{base}_part{idx:03d}.pdf")
            part.save(out_path, garbage=3, deflate=True)
            part.close()
            written.append(out_path)
        return written

    def close(self) -> None:
        for doc in self.documents:
            doc.close()
        self.documents.clear()

    def images_to_pdf(self, image_paths, name: str = "Images.pdf") -> "PdfDocumentModel":
        """Create a new PDF where each image becomes one page.

        Images that fail to convert are skipped; raises only if none succeed.
        """
        doc = fitz.open()
        model = PdfDocumentModel(doc=doc, name=name)
        added = 0
        errors = []
        for path in image_paths:
            try:
                model.insert_image_as_page(path, snapshot=False)
                added += 1
            except Exception as exc:
                errors.append(f"{path}: {exc}")
        if added == 0:
            raise RuntimeError(
                "None of the selected images could be added.\n" + "\n".join(errors))
        model.modified = True
        return model
