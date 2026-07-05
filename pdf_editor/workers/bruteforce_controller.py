"""Qt controller that drives the multi-process password-recovery engine.

Runs in its own ``QThread`` and coordinates a ``ProcessPoolExecutor`` so the
GUI stays responsive while many CPU cores hammer through candidate passwords.
Emits per-worker activity so the UI can show what each thread is checking.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from typing import Optional

from PySide6.QtCore import QThread, Signal

from pdf_editor.core import password_recovery as pr


class BruteForceController(QThread):
    # tried_count, attempts_per_second, elapsed_seconds, last_candidate
    progress = Signal(int, float, float, str)
    # worker_slot, sampled_candidates (list of str), batch_count
    workerActivity = Signal(int, object, int)
    # password_or_None, tried_count, status ("found" | "exhausted" | "cancelled" | "error")
    finished = Signal(object, int, str)

    def __init__(self, pdf_path: str, config: dict, workers: int = 0,
                 batch_size: int = 2000, parent=None):
        super().__init__(parent)
        self.pdf_path = pdf_path
        self.config = config
        self.workers = workers or (os.cpu_count() or 4)
        self.batch_size = max(10, batch_size)
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:  # noqa: C901 - inherent coordination complexity
        start_time = time.monotonic()
        tried = 0
        found: Optional[str] = None
        status = "exhausted"
        executor: Optional[ProcessPoolExecutor] = None

        try:
            generator = pr.build_generator(self.config)
            batches = pr.chunked(generator, self.batch_size)
            executor = ProcessPoolExecutor(
                max_workers=self.workers,
                initializer=pr._init_worker,
                initargs=(self.pdf_path,),
            )
            # One in-flight batch per worker slot, so the UI maps cleanly to
            # "threads". future -> slot index.
            future_slot = {}
            for slot in range(self.workers):
                batch = next(batches, None)
                if batch is None:
                    break
                future_slot[executor.submit(pr._try_batch, batch)] = slot

            last_emit = 0.0
            while future_slot and found is None and not self._cancel:
                done, _ = wait(list(future_slot), timeout=0.25,
                               return_when=FIRST_COMPLETED)
                for future in done:
                    slot = future_slot.pop(future)
                    try:
                        result_pw, count, samples = future.result()
                    except Exception:
                        result_pw, count, samples = None, 0, []
                    tried += count
                    self.workerActivity.emit(slot, samples, count)
                    if result_pw is not None:
                        found = result_pw
                        break
                    if not self._cancel:
                        nxt = next(batches, None)
                        if nxt is not None:
                            future_slot[executor.submit(pr._try_batch, nxt)] = slot

                elapsed = time.monotonic() - start_time
                rate = tried / elapsed if elapsed > 0 else 0.0
                now = time.monotonic()
                if now - last_emit > 0.12 or found is not None:
                    self.progress.emit(tried, rate, elapsed, "")
                    last_emit = now

            if self._cancel:
                status = "cancelled"
            elif found is not None:
                status = "found"
            else:
                status = "exhausted"

        except Exception as exc:  # pragma: no cover - defensive
            status = "error"
            self.finished.emit(str(exc), tried, "error")
            self._hard_shutdown(executor)
            return
        finally:
            self._hard_shutdown(executor)

        self.finished.emit(found, tried, status)

    @staticmethod
    def _hard_shutdown(executor: Optional[ProcessPoolExecutor]) -> None:
        """Shut the pool down and forcibly terminate any still-running worker
        processes so a cancel stops CPU usage immediately."""
        if executor is None:
            return
        # Terminate the underlying processes right away (cancel_futures only
        # drops *pending* work, not the batch a worker is mid-way through).
        try:
            procs = list(getattr(executor, "_processes", {}).values())
        except Exception:
            procs = []
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        try:
            executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            executor.shutdown(wait=False)
